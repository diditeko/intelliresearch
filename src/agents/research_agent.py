from typing import Dict,List,Any,Optional
from dataclasses import dataclass
import logging
from datetime import datetime

from src.agents.base_agent import BaseAgent, AgentRole
from langchain_core.documents import Document
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser

from config.prompt_loader import load_prompt

logger = logging.getLogger(__name__)


def _sanitize(obj: Any) -> Any:
    """Recursively convert non-JSON-serializable types to Python natives."""
    from datetime import datetime, date

    try:
        import numpy as np
        if isinstance(obj, np.floating):
            return float(obj)
        if isinstance(obj, np.integer):
            return int(obj)
        if isinstance(obj, np.ndarray):
            return obj.tolist()
    except ImportError:
        pass

    if isinstance(obj, datetime):
        return obj.isoformat()
    if isinstance(obj, date):
        return obj.isoformat()
    if isinstance(obj, dict):
        return {k: _sanitize(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_sanitize(v) for v in obj]
    if isinstance(obj, (bytes, set, frozenset)):
        return str(obj)
    return obj

@dataclass
class ResearchResult:
    """Structured research result"""
    query: str
    sources: List[Dict[str, Any]]
    synthesis: str
    key_finding: List[str]
    confidence_score:float
    timestamp: Optional[datetime]= None

    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now()

    def to_dict(self) -> Dict:
        """convert to dictionary"""
        return {
            "query" : self.query,
            "sources": self.sources,
            "synthesis": self.synthesis,
            "key_finding":self.key_finding,
            "confidence_score": self.confidence_score,
            "timestamp": self.timestamp

        }
    
class ResearchAgent(BaseAgent):
    """
    Research Agent - Specialized in information gathering
    
    This agent combines:
    1. Web search for current information
    2. RAG retrieval from knowledge base
    3. Multi-source synthesis
    4. Source validation
    """
    
    def __init__(
        self,
        name:str = "Research Agent",
        llm=None,
        retriever=None,
        web_search_tool=None,
        max_sources:int= 10,
        min_confidence:float= 0.6,
        config: Optional[Dict] = None
    ):
        """
        Initialize Research Agent
        
        Args:
            name: Agent name
            llm: Language model instance
            retriever: Hybrid Retriever for RAG
            web_search_tool: Web search tool (Tavily, SerpAPI, etc)
            max_sources: Maximum number of sources to gather
            min_confidence: Minimum confidence threshold
            config: Additional configuration
        """
        #initialize base agent

        super().__init__(
            name=name,
            role= AgentRole.RESEARCH,
            llm=llm,
            retriever=retriever,
            tools=[web_search_tool] if web_search_tool else [],
            config=config
        )      

        self.web_search_tool = web_search_tool
        self.max_sources = max_sources
        self.min_confidence = min_confidence

        self.research_history: List[ResearchResult] = []

        logger.info(f"{self.name} initialized with max sources = {max_sources}")

    def _process_task(self, task: str, context: Dict = None) -> Dict:
        """
        Core research processing logic
        
        Process:
        1. Search knowledge base (RAG)
        2. Search web for current info
        3. Validate sources
        4. Synthesize findings
        5. Extract key insights
        
        Args:
            task: Research query/task
            context: Additional context
            
        Returns:
            Research results
        """

        logger.info(f"{self.name} -  Starting Research on '{task}'")

        # Step 1: Gather from knowledge base (RAG)
        kb_sources = self._search_knowledge_base(task)
        logger.info(f"  ✓ Found {len(kb_sources)} sources from knowledge base")

        # Step 2: Search web for current information
        web_sources = self._search_web(task)
        logger.info(F"✓ Found {len(web_sources)} sources from knowledge base")

        # Step 3: Combine and validate sources
        all_sources = kb_sources + web_sources
        validated_sources = self._validate_sources(all_sources, task)
        logger.info(F"✓ Found {len(validated_sources)} sources from knowledge base")

        # Step 4: Synthesize findings
        synthesis = self._synthesize_findings(task, validated_sources)
        logger.info(f"  ✓ Synthesized findings ({len(synthesis)} chars)")
        
        # Step 5: Extract key findings
        key_findings = self._extract_key_findings(synthesis, validated_sources)
        logger.info(f"  ✓ Extracted {len(key_findings)} key findings")
        
        # Step 6: Calculate confidence score
        confidence = self._calculate_confidence(validated_sources)
        logger.info(f"  ✓ Confidence score: {confidence:.2f}")

        # Create research result
        result = ResearchResult(
            query=task,
            sources=validated_sources,
            synthesis=synthesis,
            key_finding=key_findings,
            confidence_score=confidence
        )

        # Store in history
        self.research_history.append(result)
        
        # Optionally store in RAG for future use
        if context and context.get("store_in_rag", True):
            self._store_in_knowledge_base(result)
        
        logger.info(f"✅ {self.name} - Research completed successfully")
        
        return result.to_dict()
    
    def _validate_input(self, task: str) -> bool:
        """
        Validate research task input
        
        Args:
            task: Task to validate
            
        Returns:
            True if valid
        """
        if not task or not task.strip():
            logger.warning("Empty research task")
            return False
        
        if len(task.strip()) < 5:
            logger.warning("Research task too short")
            return False
        
        return True
    
    def get_capabilities(self) -> List[str]:
        """
        Return agent capabilities
        
        Returns:
            List of capabilities
        """
        capabilities = [
            "Search and retrieve information from knowledge base",
            "Perform web searches for current information",
            "Synthesize information from multiple sources",
            "Validate source credibility and relevance",
            "Extract key findings and insights",
            "Store research results for future reference"
        ]
        
        if self.web_search_tool:
            capabilities.append("Real-time web search enabled")
        
        if self.retriever:
            capabilities.append("RAG-powered knowledge base access")
        
        return capabilities
    
    # ========================================================================
    # RESEARCH-SPECIFIC METHODS
    # ========================================================================
    
    def _search_knowledge_base(self, query: str) -> List[Dict]:
        """
        Search internal knowledge base using RAG
        
        Args:
            query: Search query
            
        Returns:
            List of source documents
        """
        if not self.retriever:
            logger.warning("No retriever available, skipping KB search")
            return []
        
        try:
            logger.debug(f"🔍 Searching knowledge base for: '{query}'")
            
            # Use hybrid retriever to get documents
            docs = self.retriever.retrieve_documents_only(query)
            
            # Convert to source format — sanitize numpy types from Qdrant metadata
            sources = []
            for doc in docs:
                source = _sanitize({
                    "content": doc.page_content,
                    "metadata": doc.metadata,
                    "source_type": "knowledge_base",
                    "title": doc.metadata.get("title", "Unknown"),
                    "url": doc.metadata.get("url", None),
                    "date": doc.metadata.get("date", None),
                    "relevance_score": doc.metadata.get("score", 0.0),
                })
                sources.append(source)
            
            return sources
            
        except Exception as e:
            logger.error(f"Knowledge base search failed: {str(e)}")
            return []
    
    def _search_web(self, query: str) -> List[Dict]:
        """
        Search web for current information
        
        Args:
            query: Search query
            
        Returns:
            List of web sources
        """
        if not self.web_search_tool:
            logger.warning("No web search tool available")
            return []
        
        try:
            logger.debug(f"🌐 Searching web for: '{query}'")
            
            # Use web search tool
            results = self.web_search_tool.invoke({"query": query})
            
            # Parse results (format depends on tool used)
            sources = []
            
            # Handle different web search tool formats
            if isinstance(results, list):
                # List of results
                for result in results[:self.max_sources]:
                    source = _sanitize({
                        "content": result.get("content", result.get("snippet", "")),
                        "metadata": {
                            "title": result.get("title", "Unknown"),
                            "url": result.get("url", result.get("link", "")),
                            "date": result.get("date", datetime.now().isoformat())
                        },
                        "source_type": "web",
                        "title": result.get("title", "Unknown"),
                        "url": result.get("url", result.get("link", "")),
                        "relevance_score": result.get("score", 0.0),
                    })
                    sources.append(source)

            elif isinstance(results, dict):
                # Single result or structured response
                content = results.get("content", results.get("answer", ""))
                if content:
                    source = _sanitize({
                        "content": content,
                        "metadata": results.get("metadata", {}),
                        "source_type": "web",
                        "title": results.get("title", "Web Search Result"),
                        "url": results.get("url", ""),
                        "relevance_score": 0.8,
                    })
                    sources.append(source)
            
            logger.debug(f"  ✓ Found {len(sources)} web sources")
            return sources
            
        except Exception as e:
            logger.error(f"Web search failed: {str(e)}")
            return []
    
    def _validate_sources(self, sources: List[Dict], query: str) -> List[Dict]:
        """
        Validate and rank sources by relevance and credibility
        
        Args:
            sources: List of sources to validate
            query: Original query for relevance checking
            
        Returns:
            Validated and ranked sources
        """
        if not sources:
            return []
        
        logger.debug(f"🔍 Validating {len(sources)} sources...")
        
        validated = []
        
        for source in sources:
            # Basic validation
            if not source.get("content"):
                continue
            
            # Calculate relevance (simple heuristic, can be enhanced with LLM)
            relevance = self._calculate_relevance(source, query)
            source["relevance_score"] = relevance
            
            # Check credibility
            credibility = self._assess_credibility(source)
            source["credibility_score"] = credibility
            
            # Combined score
            source["combined_score"] = (relevance * 0.6) + (credibility * 0.4)
            
            validated.append(source)
        
        # Sort by combined score
        validated.sort(key=lambda x: x["combined_score"], reverse=True)
        
        # Take top N
        top_sources = validated[:self.max_sources]
        
        logger.debug(f"  ✓ Validated {len(top_sources)} sources")
        
        return top_sources
    
    def _calculate_relevance(self, source: Dict, query: str) -> float:
        """
        Calculate source relevance to query
        
        Simple implementation - can be enhanced with embedding similarity
        """
        content = (source.get("content") or "").lower()
        query_terms = query.lower().split()
        
        # Count query term matches
        matches = sum(1 for term in query_terms if term in content)
        relevance = min(matches / len(query_terms), 1.0)
        
        # Boost if from knowledge base (already vetted)
        if source.get("source_type") == "knowledge_base":
            relevance = min(relevance + 0.2, 1.0)
        
        # Use existing score if available
        if "relevance_score" in source and source["relevance_score"] > 0:
            relevance = max(relevance, source["relevance_score"])
        
        return relevance
    
    def _assess_credibility(self, source: Dict) -> float:
        """
        Assess source credibility
        
        Simple heuristic - can be enhanced with domain reputation DB
        """
        credibility = 0.5  # Default
        
        # Knowledge base sources are highly credible
        if source.get("source_type") == "knowledge_base":
            credibility = 0.9
        
        # Check for trusted domains (example)
        url = source.get("url") or ""
        trusted_domains = [
            ".gov", ".edu", ".org",
            "reuters.com", "bloomberg.com", "techcrunch.com",
            "mckinsey.com", "bcg.com", "worldbank.org"
        ]
        
        if any(domain in url for domain in trusted_domains):
            credibility = min(credibility + 0.3, 1.0)
        
        # Check if has date (more credible if recent)
        if source.get("date"):
            credibility = min(credibility + 0.1, 1.0)
        
        return credibility
    
    def _synthesize_findings(self, query: str, sources: List[Dict]) -> str:
        """
        Synthesize findings from multiple sources using LLM
        
        Args:
            query: Original query
            sources: Validated sources
            
        Returns:
            Synthesized findings
        """
        if not sources:
            return "No sources found to synthesize."
        
        logger.debug(f"🧬 Synthesizing findings from {len(sources)} sources...")
        
        # Prepare context from sources
        context_parts = []
        for i, source in enumerate(sources, 1):
            context_parts.append(
                f"[Source {i}] {source.get('title', 'Unknown')}\n"
                f"{source.get('content', '')[:500]}...\n"
            )
        
        context = "\n---\n".join(context_parts)
        
        prompt_text = load_prompt("research_agent", "synthesis")
        prompt = ChatPromptTemplate.from_template(prompt_text)
        
        # Generate synthesis
        chain = prompt | self.llm | StrOutputParser()
        synthesis = chain.invoke({
            "query": query,
            "context": context
        })
        
        return synthesis
    
    def _extract_key_findings(self, synthesis: str, sources: List[Dict]) -> List[str]:
        """
        Extract key findings from synthesis
        
        Args:
            synthesis: Synthesized text
            sources: Source documents
            
        Returns:
            List of key findings
        """
        logger.debug("📌 Extracting key findings...")
        
        prompt_text = load_prompt("research_agent", "key_finding")
        prompt = ChatPromptTemplate.from_template(prompt_text)
        
        chain = prompt | self.llm | StrOutputParser()
        findings_text = chain.invoke({"synthesis": synthesis})
        
        # Parse findings (split by newlines)
        findings = [
            f.strip() 
            for f in findings_text.split("\n") 
            if f.strip() and len(f.strip()) > 10
        ]
        
        return findings[:5]  # Max 5 findings
    
    def _calculate_confidence(self, sources: List[Dict]) -> float:
        """
        Calculate overall confidence in research results
        
        Args:
            sources: Validated sources
            
        Returns:
            Confidence score (0-1)
        """
        if not sources:
            return 0.0
        
        # Average of source scores
        avg_relevance = sum(s.get("relevance_score", 0) for s in sources) / len(sources)
        avg_credibility = sum(s.get("credibility_score", 0) for s in sources) / len(sources)
        
        # Number of sources factor
        source_factor = min(len(sources) / self.max_sources, 1.0)
        
        # Combined confidence
        confidence = (avg_relevance * 0.4) + (avg_credibility * 0.4) + (source_factor * 0.2)
        
        return round(confidence, 2)
    
    def _store_in_knowledge_base(self, result: ResearchResult):
        """
        Store research results in knowledge base for future use
        
        Args:
            result: Research result to store
        """
        # This would integrate with your document processor and vector store
        # For now, just log
        logger.info(f"📚 Storing research result in knowledge base: '{result.query}'")
        
        # TODO: Implementation
        # 1. Convert result to Document
        # 2. Process through chunking
        # 3. Generate embeddings
        # 4. Store in vector DB
        
        pass
    
    # ========================================================================
    # PUBLIC UTILITY METHODS
    # ========================================================================
    
    def quick_search(self, query: str, max_results: int = 5) -> List[Dict]:
        """
        Quick search without full synthesis
        
        Args:
            query: Search query
            max_results: Maximum results to return
            
        Returns:
            List of sources
        """
        logger.info(f"🔍 Quick search: '{query}'")
        
        # Search both KB and web
        kb_sources = self._search_knowledge_base(query)
        web_sources = self._search_web(query)
        
        # Combine and validate
        all_sources = kb_sources + web_sources
        validated = self._validate_sources(all_sources, query)
        
        return validated[:max_results]
    
    def get_research_history(self, limit: int = 10) -> List[Dict]:
        """
        Get recent research history
        
        Args:
            limit: Number of recent results to return
            
        Returns:
            List of research results
        """
        return [r.to_dict() for r in self.research_history[-limit:]]
