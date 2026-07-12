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
        background: "var(--background)",
        foreground: "var(--foreground)",
        nb: {
          bg: "var(--nb-bg)",
          surface: "var(--nb-surface)",
          elevated: "var(--nb-elevated)",
          hover: "var(--nb-hover)",
          border: "var(--nb-border)",
          "border-subtle": "var(--nb-border-subtle)",
          text: "var(--nb-text)",
          muted: "var(--nb-muted)",
          accent: "var(--nb-accent)",
          "accent-hover": "var(--nb-accent-hover)",
          "accent-muted": "var(--nb-accent-muted)",
          danger: "var(--nb-danger)",
          highlight: "var(--nb-highlight)",
        },
      },
    },
  },
  plugins: [],
};
export default config;
