import "./globals.css";
import type { Metadata } from "next";
import { Inter, Manrope } from "next/font/google";

const bodyFont = Inter({
  subsets: ["latin"],
  variable: "--font-body"
});

const headingFont = Manrope({
  subsets: ["latin"],
  variable: "--font-heading"
});

export const metadata: Metadata = {
  title: "WealthAI",
  description: "Agentic portfolio manager"
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className={`${bodyFont.variable} ${headingFont.variable}`}>{children}</body>
    </html>
  );
}
