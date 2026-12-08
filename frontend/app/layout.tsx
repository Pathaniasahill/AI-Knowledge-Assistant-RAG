import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Knowbase AI — Your knowledge, connected",
  description: "A source-grounded workspace for your documents and ideas. Knowbase AI development preview.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
