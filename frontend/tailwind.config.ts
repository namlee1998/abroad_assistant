import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{js,ts,jsx,tsx}", "./components/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#1e2328",
        paper: "#fbfaf7",
        jade: "#0f766e",
        coral: "#c2410c",
        saffron: "#b45309"
      },
      boxShadow: {
        panel: "0 12px 32px rgba(30,35,40,0.10)"
      }
    }
  },
  plugins: []
};

export default config;
