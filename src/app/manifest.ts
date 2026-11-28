import type { MetadataRoute } from "next";

export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "Schichtplaner Gelb",
    short_name: "Schicht Gelb",
    start_url: "/",
    display: "standalone",
    background_color: "#f8fafc",
    theme_color: "#eab308",
    icons: [{ src: "/icon.svg", sizes: "any", type: "image/svg+xml" }],
  };
}
