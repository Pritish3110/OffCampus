/** @type {import('tailwindcss').Config} */
export default {
  darkMode: "class",
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#101828",
        sunrise: "#f97316",
        pine: "#0f766e",
        sand: "#f8f5ef"
      },
      boxShadow: {
        glow: "0 20px 45px rgba(15, 23, 42, 0.16)"
      }
    }
  },
  plugins: []
};

