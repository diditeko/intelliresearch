from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field
import logging
from datetime import datetime
import re

from src.agents.base_agent import BaseAgent, AgentRole
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser

from config.prompt_loader import load_prompt

logger = logging.getLogger(__name__)


@dataclass
class ClaimVerification:
    """Single claim verification result"""
    claim: str
    verdict: str  # VERIFIED, PARTIALLY_VERIFIED, UNVERIFIED, CONTRADICTED
    confidence: float
    explanation: str
    evidence: List[str] = field(default_factory=list)


@dataclass
class FactCheckResult:
    """Full fact-check result"""
    original_text: str
    claims: List[Dict[str, Any]]
    overall_accuracy: float
    flagged_issues: List[str]
    assessment: str
    metadata: Dict[str, Any] = field(default_factory=dict)
    timestamp: Optional[datetime] = None

    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now()

    def to_dict(self) -> Dict:
        return {
            "original_text": self.original_text[:500],
            "claims": self.claims,
            "overall_accuracy": self.overall_accuracy,
            "flagged_issues": self.flagged_issues,
            "assessment": self.assessment,
            "metadata": self.metadata,
            "timestamp": self.timestamp.isoformat(),
        }


class FactCheckerAgent(BaseAgent):
    """
    Fact-Checker Agent - Specialized in claim verification

    This agent:
    1. Extracts verifiable claims from research/report text
    2. Verifies each claim against the knowledge base (RAG)
    3. Optionally cross-references with web sources
    4. Scores each claim and provides overall accuracy
    5. Flags issues and contradictions
    """

    VERDICTS = ["VERIFIED", "PARTIALLY_VERIFIED", "UNVERIFIED", "CONTRADICTED"]

    def __init__(
        self,
        name: str = "Fact Checker Agent",
        llm=None,
        retriever=None,
        web_search_tool=None,
        confidence_threshold: float = 0.7,
        config: Optional[Dict] = None,
    ):
        super().__init__(
            name=name,
            role=AgentRole.FACT_CHECKER,
            llm=llm,
            retriever=retriever,
            tools=[web_search_tool] if web_search_tool else [],
            config=config,
        )

        self.web_search_tool = web_search_tool
        self.confidence_threshold = confidence_threshold

        self.check_history: List[FactCheckResult] = []

        logger.info(f"{self.name} initialized (threshold={confidence_threshold})")

    def _process_task(self, task: str, context: Dict = None) -> Dict:
        """
        Core fact-checking logic

        Args:
            task: Fact-check instruction
            context: Dict with 'text_to_verify' and optionally 'sources'

        Returns:
            Fact-check results
        """
        logger.info(f"{self.name} - Starting fact-check")
        context = context or {}

        # Step 1: Get text to verify
        text_to_verify = context.get("text_to_verify", task)
        original_sources = context.get("sources", [])

        # Step 2: Extract claims
        claims = self._extract_claims(text_to_verify)
        logger.info(f"  Extracted {len(claims)} verifiable claims")

        # Step 3: Verify each claim
        verified_claims = []
        flagged_issues = []

        for i, claim in enumerate(claims, 1):
            logger.info(f"  Verifying claim {i}/{len(claims)}: {claim[:60]}...")

            verification = self._verify_claim(claim, original_sources)
            verified_claims.append(verification)

            if verification["verdict"] in ("CONTRADICTED", "UNVERIFIED"):
                flagged_issues.append(
                    f"{verification['verdict']}: {claim[:100]} - {verification['explanation']}"
                )

        # Step 4: Calculate overall accuracy
        overall_accuracy = self._calculate_accuracy(verified_claims)
        logger.info(f"  Overall accuracy: {overall_accuracy:.1%}")

        # Step 5: Generate assessment
        assessment = self._generate_assessment(verified_claims)
        logger.info("  Assessment generated")

        result = FactCheckResult(
            original_text=text_to_verify,
            claims=verified_claims,
            overall_accuracy=overall_accuracy,
            flagged_issues=flagged_issues,
            assessment=assessment,
            metadata={
                "total_claims": len(claims),
                "verified_count": sum(1 for c in verified_claims if c["verdict"] == "VERIFIED"),
                "contradicted_count": sum(1 for c in verified_claims if c["verdict"] == "CONTRADICTED"),
                "confidence_threshold": self.confidence_threshold,
            },
        )

        self.check_history.append(result)
        logger.info(f"{self.name} - Fact-check completed")

        return result.to_dict()

    def _validate_input(self, task: str) -> bool:
        if not task or not task.strip():
            logger.warning("Empty fact-check task")
            return False
        if len(task.strip()) < 10:
            logger.warning("Fact-check task too short")
            return False
        return True

    def get_capabilities(self) -> List[str]:
        capabilities = [
            "Extract verifiable claims from text",
            "Verify claims against knowledge base",
            "Score claim accuracy and confidence",
            "Flag contradictions and unsupported claims",
            "Generate overall accuracy assessment",
        ]
        if self.web_search_tool:
            capabilities.append("Cross-reference claims with web sources")
        if self.retriever:
            capabilities.append("Verify against RAG knowledge base")
        return capabilities

    # ========================================================================
    # FACT-CHECKING METHODS
    # ========================================================================

    def _extract_claims(self, text: str) -> List[str]:
        """Extract verifiable claims from text using LLM"""
        prompt_text = load_prompt("fact_checker_agent", "extract_claims")
        prompt = ChatPromptTemplate.from_template(prompt_text)

        chain = prompt | self.llm | StrOutputParser()
        claims_text = chain.invoke({"text": text[:3000]})

        claims = [
            c.strip()
            for c in claims_text.split("\n")
            if c.strip() and len(c.strip()) > 15
        ]

        return claims[:15]  # Max 15 claims

    def _verify_claim(self, claim: str, original_sources: List[Dict]) -> Dict:
        """Verify a single claim against KB and optionally web"""

        # Gather evidence from knowledge base
        kb_evidence = self._get_kb_evidence(claim)

        # Gather evidence from original sources
        source_evidence = self._get_source_evidence(claim, original_sources)

        # Combine evidence
        all_evidence = kb_evidence + source_evidence

        # Use LLM to verify
        evidence_text = "\n".join(
            f"[{i+1}] {e[:300]}" for i, e in enumerate(all_evidence[:5])
        )
        sources_text = "\n".join(
            f"- {s.get('title', 'Unknown')}: {s.get('content', '')[:200]}"
            for s in original_sources[:3]
        )

        prompt_text = load_prompt("fact_checker_agent", "verify_claim")
        prompt = ChatPromptTemplate.from_template(prompt_text)

        chain = prompt | self.llm | StrOutputParser()
        response = chain.invoke({
            "claim": claim,
            "evidence": evidence_text if evidence_text else "No direct evidence found",
            "sources": sources_text if sources_text else "No original sources available",
        })

        # Parse the structured response
        return self._parse_verification_response(claim, response)

    def _get_kb_evidence(self, claim: str) -> List[str]:
        """Retrieve evidence from knowledge base"""
        if not self.retriever:
            return []

        try:
            docs = self.retriever.retrieve_documents_only(claim)
            return [doc.page_content[:500] for doc in docs[:3]]
        except Exception as e:
            logger.warning(f"KB evidence retrieval failed: {e}")
            return []

    def _get_source_evidence(self, claim: str, sources: List[Dict]) -> List[str]:
        """Extract relevant evidence from original sources"""
        evidence = []
        claim_lower = claim.lower()
        claim_terms = set(claim_lower.split())

        for source in sources:
            content = source.get("content", "")
            if not content:
                continue

            # Simple relevance check: overlap of terms
            content_lower = content.lower()
            overlap = sum(1 for term in claim_terms if term in content_lower)

            if overlap >= 2:
                evidence.append(content[:500])

        return evidence[:3]

    def _parse_verification_response(self, claim: str, response: str) -> Dict:
        """Parse LLM verification response into structured format"""
        verdict = "UNVERIFIED"
        confidence = 0.5
        explanation = ""
        evidence = []

        for line in response.split("\n"):
            line = line.strip()
            upper_line = line.upper()

            if upper_line.startswith("VERDICT:"):
                v = line.split(":", 1)[1].strip().upper()
                if v in self.VERDICTS:
                    verdict = v

            elif upper_line.startswith("CONFIDENCE:"):
                try:
                    val = re.search(r"[\d.]+", line.split(":", 1)[1])
                    if val:
                        confidence = float(val.group())
                        if confidence > 1:
                            confidence = confidence / 100
                except (ValueError, IndexError):
                    pass

            elif upper_line.startswith("EXPLANATION:"):
                explanation = line.split(":", 1)[1].strip()

            elif upper_line.startswith("EVIDENCE:"):
                evidence.append(line.split(":", 1)[1].strip())

        return {
            "claim": claim,
            "verdict": verdict,
            "confidence": round(confidence, 2),
            "explanation": explanation,
            "evidence": evidence,
        }

    def _calculate_accuracy(self, verified_claims: List[Dict]) -> float:
        """Calculate overall accuracy score"""
        if not verified_claims:
            return 0.0

        score_map = {
            "VERIFIED": 1.0,
            "PARTIALLY_VERIFIED": 0.6,
            "UNVERIFIED": 0.2,
            "CONTRADICTED": 0.0,
        }

        total_score = sum(
            score_map.get(c["verdict"], 0.2) * c.get("confidence", 0.5)
            for c in verified_claims
        )

        return round(total_score / len(verified_claims), 2)

    def _generate_assessment(self, verified_claims: List[Dict]) -> str:
        """Generate overall accuracy assessment"""
        # Format verification results for the prompt
        results_text = "\n".join(
            f"- Claim: {c['claim'][:100]}\n  Verdict: {c['verdict']} (confidence: {c['confidence']})\n  Explanation: {c['explanation']}"
            for c in verified_claims
        )

        prompt_text = load_prompt("fact_checker_agent", "assessment")
        prompt = ChatPromptTemplate.from_template(prompt_text)

        chain = prompt | self.llm | StrOutputParser()
        return chain.invoke({"verification_results": results_text})
