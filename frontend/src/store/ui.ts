import { create } from "zustand";
import { persist } from "zustand/middleware";

export type MotionPref = "system" | "reduced";

interface UIState {
  sidebarCollapsed: boolean;
  commandOpen: boolean;
  motionPref: MotionPref;
  selectedHypothesisId: string | null;
  inspectedEvidenceId: string | null;
  toggleSidebar: () => void;
  setCommandOpen: (open: boolean) => void;
  setMotionPref: (p: MotionPref) => void;
  selectHypothesis: (id: string | null) => void;
  inspectEvidence: (id: string | null) => void;
}

export const useUI = create<UIState>()(
  persist(
    (set) => ({
      sidebarCollapsed: false,
      commandOpen: false,
      motionPref: "system",
      selectedHypothesisId: null,
      inspectedEvidenceId: null,
      toggleSidebar: () => set((s) => ({ sidebarCollapsed: !s.sidebarCollapsed })),
      setCommandOpen: (commandOpen) => set({ commandOpen }),
      setMotionPref: (motionPref) => set({ motionPref }),
      selectHypothesis: (selectedHypothesisId) => set({ selectedHypothesisId }),
      inspectEvidence: (inspectedEvidenceId) => set({ inspectedEvidenceId }),
    }),
    { name: "circuit-ui", partialize: (s) => ({ sidebarCollapsed: s.sidebarCollapsed, motionPref: s.motionPref }) },
  ),
);
