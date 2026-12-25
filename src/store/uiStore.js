import { create } from 'zustand';

/**
 * Transient UI state shared across pages: slow-backend / cold-start banner
 * and mobile navigation drawer.
 */
export const useUiStore = create((set) => ({
  isWaitingForServer: false,
  coldStartDemoActive: false,
  mobileMenuOpen: false,

  setWaitingForServer: (value) => set({ isWaitingForServer: value }),
  triggerColdStartDemo: () => {
    set({ coldStartDemoActive: true, isWaitingForServer: true });
    window.setTimeout(() => {
      set({ coldStartDemoActive: false, isWaitingForServer: false });
    }, 4000);
  },
  setMobileMenuOpen: (value) => set({ mobileMenuOpen: value }),
}));
