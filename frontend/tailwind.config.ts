import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./components/**/*.{js,ts,jsx,tsx,mdx}",
    "./app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        background: "#FFFFFF",
        surface: "#F7F7F5",
        "surface-2": "#EDEDEA",
        border: "#E0E0DC",
        "text-primary": "#111111",
        "text-secondary": "#666666",
        "text-tertiary": "#999999",
        positive: "#1A6B35",
        negative: "#C0392B",
        neutral: "#1B5EA6",
        accent: "#111111",
      },
      fontFamily: {
        display: ["Syne", "sans-serif"],
        sans: ["DM Sans", "sans-serif"],
        mono: ["DM Mono", "monospace"],
      },
    },
  },
  plugins: [],
};

export default config;
