import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        background: "#FFFFFF",
        secondary: "#F8FAFC",
        card: "#FFFFFF",
        primary: {
          text: "#111827",
          action: "#2563EB",
          actionHover: "#1D4ED8",
          border: "#E5E7EB",
        },
        slate: {
          secondary: "#64748B",
          muted: "#94A3B8",
          subtleBorder: "#F1F5F9",
        },
        semantic: {
          success: "#16A34A",
          warning: "#D97706",
          danger: "#DC2626",
          info: "#0284C7",
        },
      },
      fontFamily: {
        sans: ["Inter", "-apple-system", "BlinkMacSystemFont", "Segoe UI", "Roboto", "sans-serif"],
      },
      borderRadius: {
        DEFAULT: "0.375rem",
        md: "0.375rem",
        lg: "0.5rem",
      },
      boxShadow: {
        subtle: "0 1px 2px 0 rgba(0, 0, 0, 0.03)",
      },
    },
  },
  plugins: [],
};

export default config;
