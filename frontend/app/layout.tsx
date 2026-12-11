import type { Metadata, Viewport } from "next";
import type { ReactNode } from "react";
import "./globals.css";
export const metadata: Metadata = {
  title: "FORME — Considered essentials",
  description: "Modern wardrobe essentials with thoughtful customer care.",
  manifest: "/manifest.webmanifest",
  applicationName: "FORME",
  icons: { icon: "/app-icon.svg", apple: "/app-icon.svg" },
  appleWebApp: { capable: true, statusBarStyle: "black-translucent", title: "FORME" },
};
export const viewport: Viewport = { themeColor: "#171715", width: "device-width", initialScale: 1 };
export default function RootLayout({ children }: Readonly<{ children: ReactNode }>) {
  return <html lang="en"><body>{children}<script dangerouslySetInnerHTML={{__html:'if ("serviceWorker" in navigator) { window.addEventListener("load", () => navigator.serviceWorker.register("/sw.js").catch(() => {})); }'}} /></body></html>;
}
