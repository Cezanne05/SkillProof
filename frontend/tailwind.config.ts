import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./src/**/*.{js,ts,jsx,tsx,mdx}"],
  theme: {
    extend: {
      colors: {
        canvas: "#FFFFFF",
        surface: "#FFFFFF",
        subtle: "#F3F5F7",
        obsidian: {
          DEFAULT: "#0F1419",
          soft: "#1B222A",
        },
        skybrand: {
          deep: "#06569B",
          mid: "#0B74C8",
          bright: "#2097EC",
          light: "#6AC9FA",
          soft: "#EAF6FE",
        },
        limeaccent: {
          DEFAULT: "#D8FF54",
          hover: "#C9F53B",
          soft: "#F2FFBE",
        },
        accent: {
          DEFAULT: "#0B74C8",
          hover: "#06569B",
          soft: "#EAF6FE",
        },
      },
      fontFamily: {
        sans: [
          "Plus Jakarta Sans",
          "Inter",
          "system-ui",
          "-apple-system",
          "Segoe UI",
          "Roboto",
          "Helvetica Neue",
          "Arial",
          "sans-serif",
        ],
        mono: [
          "ui-monospace",
          "SFMono-Regular",
          "Menlo",
          "Monaco",
          "Consolas",
          "Liberation Mono",
          "monospace",
        ],
      },
      keyframes: {
        marquee: {
          "0%": { transform: "translateX(0%)" },
          "100%": { transform: "translateX(-50%)" },
        },
        floatSlow: {
          "0%, 100%": { transform: "translateY(0px)" },
          "50%": { transform: "translateY(-8px)" },
        },
        cloudDrift: {
          "0%, 100%": { transform: "translateX(-2%) scale(1)" },
          "50%": { transform: "translateX(2%) scale(1.03)" },
        },
        fadeInUp: {
          "0%": { opacity: "0", transform: "translateY(16px)" },
          "100%": { opacity: "1", transform: "translateY(0)" },
        },
        fadeIn: {
          "0%": { opacity: "0" },
          "100%": { opacity: "1" },
        },
        scaleIn: {
          "0%": { opacity: "0", transform: "scale(0.96) translateY(8px)" },
          "100%": { opacity: "1", transform: "scale(1) translateY(0)" },
        },
        slideInLeft: {
          "0%": { opacity: "0", transform: "translateX(-16px)" },
          "100%": { opacity: "1", transform: "translateX(0)" },
        },
        growWidth: {
          "0%": { width: "0%" },
        },
      },
      animation: {
        marquee: "marquee 28s linear infinite",
        "float-slow": "floatSlow 6s ease-in-out infinite",
        "cloud-drift": "cloudDrift 18s ease-in-out infinite",
        "cloud-drift-reverse": "cloudDrift 22s ease-in-out infinite reverse",
        "fade-in-up": "fadeInUp 0.65s cubic-bezier(0.22, 1, 0.36, 1) both",
        "fade-in": "fadeIn 0.4s ease-out both",
        "scale-in": "scaleIn 0.55s cubic-bezier(0.22, 1, 0.36, 1) both",
        "slide-in-left": "slideInLeft 0.32s cubic-bezier(0.22, 1, 0.36, 1) both",
        "grow-width": "growWidth 0.9s cubic-bezier(0.22, 1, 0.36, 1) both",
      },
    },
  },
  plugins: [],
};

export default config;
