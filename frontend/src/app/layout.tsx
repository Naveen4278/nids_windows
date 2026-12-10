import type { Metadata } from "next";
import "./globals.css";
import { AppShell } from "@/components/layout/AppShell";

export const metadata: Metadata = {
  title: "Enhanced NIDS — Enterprise Cybersecurity Platform",
  description: "Next-Generation Network Intrusion Detection System with PyTorch Hardware Acceleration",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body className="bg-white min-h-screen text-[#111827]">
        <AppShell>{children}</AppShell>
      </body>
    </html>
  );
}
