import "./globals.css";
import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "WealthAI",
  description: "Agentic portfolio manager"
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
