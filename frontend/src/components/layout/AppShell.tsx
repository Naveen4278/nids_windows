"use client";

import React from "react";
import { usePathname } from "next/navigation";
import { Sidebar } from "./Sidebar";
import { TopNav } from "./TopNav";

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const isLoginPage = pathname === "/login";

  if (isLoginPage) {
    return <main className="min-h-screen bg-[#F8FAFC] flex flex-col">{children}</main>;
  }

  return (
    <div className="min-h-screen bg-white">
      <Sidebar />
      <div className="pl-64 flex flex-col min-h-screen">
        <TopNav />
        <main className="flex-1 mt-14 p-8 bg-[#FFFFFF] overflow-y-auto">{children}</main>
      </div>
    </div>
  );
}
