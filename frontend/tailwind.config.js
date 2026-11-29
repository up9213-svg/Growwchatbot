/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        groww: {
          green: "#00B386",
          "green-dark": "#009a73",
          ink: "#0E2A22",
          mist: "#F7F8F6",
        },
      },
      boxShadow: {
        soft: "0 1px 2px rgba(14, 42, 34, 0.04), 0 8px 24px rgba(14, 42, 34, 0.05)",
        card: "0 1px 2px rgba(14, 42, 34, 0.05), 0 8px 24px rgba(14, 42, 34, 0.07)",
      },
      fontFamily: {
        sans: [
          "Inter",
          "ui-sans-serif",
          "system-ui",
          "-apple-system",
          "Segoe UI",
          "Roboto",
          "Helvetica Neue",
          "Arial",
          "sans-serif",
        ],
      },
    },
  },
  plugins: [],
};
