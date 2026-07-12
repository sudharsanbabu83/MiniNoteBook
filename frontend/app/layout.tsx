import type { Metadata } from "next";
import { Inter } from "next/font/google";
import "./globals.css";
import { Providers } from "@/components/providers";

const inter = Inter({ subsets: ["latin"] });

export const metadata: Metadata = {
  title: "MiniNoteBook — Your AI research partner",
  description: "Source-grounded AI research assistant. Chat with your documents.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="dark">
      <body className={`${inter.className} min-h-screen bg-nb-bg text-nb-text antialiased`}>
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
