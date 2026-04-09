import { Provider } from 'react-redux'
import { store } from '@/store/store'
import Chat from '@/pages/Chat'
import { ThemeProvider } from '@/contexts/ThemeContext'

export default function App() {
  return (
    <ThemeProvider>
      <Provider store={store}>
        <Chat />
      </Provider>
    </ThemeProvider>
  )
}
