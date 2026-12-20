/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        canvas: "#f6f7f1",
        ink: "#1d2b24",
        forest: "#174f3b",
        leaf: "#2c7655",
        mint: "#e5f1e8",
        saffron: "#edab52",
        clay: "#ba6c4a",
        line: "#e5e9e1",
      },
      boxShadow: {
        card: "0 12px 32px rgba(34, 57, 43, 0.06)",
      },
      fontFamily: {
        sans: ["Inter", "Noto Sans Tamil", "system-ui", "sans-serif"],
      },
    },
  },
  plugins: [],
};
