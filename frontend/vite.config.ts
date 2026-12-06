import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";
import path from "node:path";

export default defineConfig(({ mode }) => {
  const env = { ...loadEnv(mode, process.cwd(), ""), ...process.env };
  const hmrPort = env.WDS_SOCKET_PORT ? Number(env.WDS_SOCKET_PORT) : undefined;
  return {
    plugins: [react()],
    envPrefix: ["VITE_", "REACT_APP_"],
    resolve: { alias: { "@": path.resolve(__dirname, "src") } },
    server: {
      host: "0.0.0.0",
      port: Number(env.PORT || 5173),
      strictPort: Boolean(env.PORT),
      allowedHosts: true,
      hmr: hmrPort ? { clientPort: hmrPort } : undefined,
      warmup: { clientFiles: ["./src/main.tsx", "./src/App.tsx", "./src/pages/*.tsx", "./src/components/**/*.tsx"] },
    },
    optimizeDeps: {
      include: [
        "react", "react-dom", "react-dom/client", "react-router-dom", "@tanstack/react-query", "zustand", "framer-motion",
        "echarts", "echarts-for-react", "@xyflow/react", "lucide-react", "cmdk", "clsx", "tailwind-merge",
        "@radix-ui/react-dialog", "@radix-ui/react-switch",
      ],
    },
    preview: { host: "0.0.0.0", port: Number(env.PORT || 4173), allowedHosts: true },
    build: {
      outDir: "build",
      chunkSizeWarningLimit: 1600,
      rollupOptions: {
        output: {
          manualChunks: { echarts: ["echarts", "echarts-for-react"], flow: ["@xyflow/react"], motion: ["framer-motion"] },
        },
      },
    },
  };
});
