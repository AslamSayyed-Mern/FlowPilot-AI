import { create } from 'zustand';
import type { User } from '@/types/auth';

interface AuthState {
  accessToken: string | null;
  user: User | null;
  isHydrated: boolean;
  setSession: (token: string, user: User) => void;
  clearSession: () => void;
  setHydrated: (hydrated: boolean) => void;
}

export const useAuthStore = create<AuthState>((set) => ({
  accessToken: null,
  user: null,
  isHydrated: false,
  setSession: (accessToken, user) => set({ accessToken, user, isHydrated: true }),
  clearSession: () => set({ accessToken: null, user: null, isHydrated: true }),
  setHydrated: (isHydrated) => set({ isHydrated }),
}));
