"use client";

import React, { useState } from "react";
import { usePathname } from "next/navigation";
import { Search, Bell, ShieldAlert, Cpu } from "lucide-react";

const routeTitles: Record<string, { category: string; title: string }> = {
  "/": { category: "Overview", title: "Security Operations Dashboard" },
  "/datasets": { category: "Dataset Pipeline", title: "Dataset Repository & Ingestion" },
  "/datasets/compare": { category: "Dataset Pipeline", title: "Dataset Benchmark Comparison" },
  "/datasets/recommend": { category: "Dataset Pipeline", title: "Dataset Recommendation Engine" },
  "/preprocessing": { category: "Data Preparation", title: "Feature Extraction & Preprocessing" },
  "/training/ml": { category: "Model Engineering", title: "Machine Learning Model Training" },
  "/training/dl": { category: "Model Engineering", title: "Deep Learning (PyTorch MPS) Training" },
  "/models/compare": { category: "Model Engineering", title: "Cross-Model Architecture Comparison" },
  "/models/select": { category: "Model Engineering", title: "Production Model Selection" },
  "/models/registry": { category: "Model Engineering", title: "Model Version Registry" },
  "/detection": { category: "Detection & Threat Intel", title: "Live Intrusion Detection Console" },
  "/history": { category: "Detection & Threat Intel", title: "Prediction & Inspection History" },
  "/analytics": { category: "Detection & Threat Intel", title: "Cyberattack Telemetry & Analytics" },
  "/explainability": { category: "Detection & Threat Intel", title: "Explainable AI (SHAP & Feature Importance)" },
  "/reports": { category: "Auditing & Compliance", title: "Security Incident Reports" },
  "/settings": { category: "Administration", title: "System & Governance Settings" },
};

export function TopNav() {
  const pathname = usePathname();
  const [showNotifications, setShowNotifications] = useState(false);

  const routeInfo = routeTitles[pathname] || {
    category: "Platform",
    title: "Security Operations Center",
  };

  return (
    <header className="h-14 bg-white border-b border-[#E5E7EB] fixed top-0 right-0 left-64 z-20 flex items-center justify-between px-6">
      
      <div className="flex items-center gap-2">
        <span className="text-xs text-[#64748B]">{routeInfo.category}</span>
        <span className="text-xs text-[#94A3B8]">/</span>
        <h1 className="text-sm font-semibold text-[#111827]">{routeInfo.title}</h1>
      </div>

      
      <div className="relative w-80 max-w-sm hidden md:block">
        <Search className="w-3.5 h-3.5 text-[#94A3B8] absolute left-3 top-1/2 -translate-y-1/2" />
        <input
          type="text"
          placeholder="Search models, flows, rules... (Press /)"
          className="w-full h-8 pl-8 pr-8 bg-[#F8FAFC] border border-[#E5E7EB] rounded text-xs text-[#111827] placeholder-[#94A3B8] focus:bg-white focus:outline-none focus:border-[#2563EB] transition-colors"
        />
        <kbd className="absolute right-2.5 top-1/2 -translate-y-1/2 px-1 py-0.2 bg-white border border-[#E5E7EB] rounded text-[10px] text-[#94A3B8] font-mono">
          /
        </kbd>
      </div>

      
      <div className="flex items-center gap-4 relative">
        <div className="relative">
          <button
            onClick={() => setShowNotifications(!showNotifications)}
            title="Notifications"
            className="p-1.5 rounded hover:bg-[#F8FAFC] text-[#64748B] hover:text-[#111827] transition-colors relative"
          >
            <Bell className="w-4 h-4" />
            <span className="absolute top-1 right-1 w-1.5 h-1.5 bg-[#2563EB] rounded-full" />
          </button>

          
          {showNotifications && (
            <div className="absolute right-0 mt-2 w-80 bg-white border border-[#E5E7EB] rounded-lg shadow-lg py-2 z-50">
              <div className="px-3.5 py-2 border-b border-[#F1F5F9] flex items-center justify-between">
                <span className="text-xs font-semibold text-[#111827]">Security Notifications</span>
                <span className="text-[10px] text-[#2563EB] font-medium cursor-pointer hover:underline">
                  Mark all read
                </span>
              </div>
              <div className="divide-y divide-[#F1F5F9]">
                <div className="px-3.5 py-2.5 hover:bg-[#F8FAFC] transition-colors cursor-pointer">
                  <div className="flex items-center gap-2 mb-1">
                    <ShieldAlert className="w-3.5 h-3.5 text-[#DC2626]" />
                    <span className="text-xs font-medium text-[#111827]">PortScan Signature Blocked</span>
                  </div>
                  <p className="text-[11px] text-[#64748B]">Source 192.168.1.105 intercepted on port 4444</p>
                  <span className="text-[10px] text-[#94A3B8] mt-1 block">2 minutes ago</span>
                </div>
                <div className="px-3.5 py-2.5 hover:bg-[#F8FAFC] transition-colors cursor-pointer">
                  <div className="flex items-center gap-2 mb-1">
                    <Cpu className="w-3.5 h-3.5 text-[#16A34A]" />
                    <span className="text-xs font-medium text-[#111827]">MPS Training Job Completed</span>
                  </div>
                  <p className="text-[11px] text-[#64748B]">PyTorch 1D-CNN Model trained with 89% accuracy</p>
                  <span className="text-[10px] text-[#94A3B8] mt-1 block">14 minutes ago</span>
                </div>
              </div>
            </div>
          )}
        </div>

        
        <div className="flex items-center gap-2 pl-2 border-l border-[#E5E7EB]">
          <div className="w-7 h-7 rounded-full bg-[#EFF6FF] border border-[#BFDBFE] flex items-center justify-center text-xs font-semibold text-[#2563EB]">
            RS
          </div>
          <div className="hidden lg:flex flex-col text-left">
            <span className="text-xs font-medium text-[#111827] leading-tight">SecOps Admin</span>
            <span className="text-[10px] text-[#64748B] leading-none">Cyber Defense Team</span>
          </div>
        </div>
      </div>
    </header>
  );
}
