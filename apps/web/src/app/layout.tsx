import "./globals.css";
import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Veloq AI Dashboard",
  description: "A startup-style multi agent dashboard for Veloq AI"
};

export default function RootLayout({
  children
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
