import type { Config } from "tailwindcss";

const config: Config = {
  darkMode: ["class"],
  content: [
    "./pages/**/*.{ts,tsx}",
    "./components/**/*.{ts,tsx}",
    "./app/**/*.{ts,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        bg: {
          primary: "#0a0e1a",
          panel: "#131823",
          hover: "#1a2033",
          elevated: "#1e2538",
        },
        accent: {
          cyan: "#00d4ff",
          blue: "#3b82f6",
        },
        success: "#00ff88",
        warning: "#ffaa00",
        error: "#ff4466",
        text: {
          primary: "#e0e6ed",
          muted: "#8892a6",
          dim: "#5a6478",
        },
        border: {
          DEFAULT: "#1e2a3a",
          bright: "#2a3a4a",
        },
      },
      fontFamily: {
        mono: ["SF Mono", "Fira Code", "monospace"],
      },
      animation: {
        "pulse-slow": "pulse 3s cubic-bezier(0.4, 0, 0.6, 1) infinite",
      },
    },
  },
  plugins: [require("tailwindcss-animate")],
};

export default config;
