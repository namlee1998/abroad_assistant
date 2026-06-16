import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Aboard China Trip Readiness",
  description: "Trip Readiness Pack generator for China travel"
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="vi">
      <body>{children}</body>
    </html>
  );
}
