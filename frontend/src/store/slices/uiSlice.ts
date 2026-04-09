import { createSlice, type PayloadAction } from '@reduxjs/toolkit'

interface Toast {
  id: string
  title: string
  description?: string
  variant: 'default' | 'destructive'
}

interface UiState {
  theme: 'dark' | 'light'
  sidebarOpen: boolean
  toasts: Toast[]
}

const initialState: UiState = {
  theme: 'dark',
  sidebarOpen: true,
  toasts: [],
}

const uiSlice = createSlice({
  name: 'ui',
  initialState,
  reducers: {
    toggleTheme(state) {
      state.theme = state.theme === 'dark' ? 'light' : 'dark'
    },
    setTheme(state, action: PayloadAction<'dark' | 'light'>) {
      state.theme = action.payload
    },
    toggleSidebar(state) {
      state.sidebarOpen = !state.sidebarOpen
    },
    addToast(state, action: PayloadAction<Omit<Toast, 'id'>>) {
      state.toasts.push({ ...action.payload, id: Date.now().toString() })
    },
    removeToast(state, action: PayloadAction<string>) {
      state.toasts = state.toasts.filter((t) => t.id !== action.payload)
    },
  },
})

export const { toggleTheme, setTheme, toggleSidebar, addToast, removeToast } = uiSlice.actions
export default uiSlice.reducer
