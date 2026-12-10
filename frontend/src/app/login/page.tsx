"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ShieldCheck, Lock, Mail, ArrowRight, KeyRound, AlertTriangle } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Alert } from "@/components/ui/Notification";
import { loginUser } from "@/lib/api";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMessage(null);
    setSuccessMessage(null);
    setLoading(true);

    try {
      const authResult = await loginUser({ email, password });
      setSuccessMessage(`Authenticated as ${authResult.user.full_name} (${authResult.user.role}). Redirecting...`);
      setTimeout(() => {
        router.push("/");
      }, 600);
    } catch (err: any) {
      setErrorMessage(err.message || "Invalid authentication credentials. Please verify your email and password.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#F8FAFC] flex flex-col justify-center items-center p-4">
      
      <div className="flex items-center gap-2.5 mb-6">
        <div className="w-8 h-8 rounded bg-[#2563EB] flex items-center justify-center text-white shadow-subtle">
          <ShieldCheck className="w-5 h-5" />
        </div>
        <div className="text-left">
          <h1 className="text-sm font-bold text-[#111827] tracking-tight">ENHANCED NIDS</h1>
          <p className="text-[10px] text-[#64748B] font-medium leading-none">Enterprise Cybersecurity Platform</p>
        </div>
      </div>

      
      <div className="w-full max-w-sm bg-white border border-[#E5E7EB] rounded-lg shadow-subtle p-6 space-y-4">
        <div>
          <h2 className="text-base font-semibold text-[#111827]">Sign in to Console</h2>
          <p className="text-xs text-[#64748B] mt-0.5">
            Enter your security analyst credentials to access the SOC dashboard.
          </p>
        </div>

        {errorMessage && (
          <Alert type="danger" title="Authentication Error">
            {errorMessage}
          </Alert>
        )}

        {successMessage && (
          <Alert type="success" title="Session Initialized">
            {successMessage}
          </Alert>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <Input
            label="Work Email"
            type="email"
            placeholder="analyst@enterprise.internal"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
          />

          <div className="space-y-1">
            <div className="flex justify-between items-center">
              <label className="text-xs font-medium text-[#111827]">Password</label>
              <a href="#" className="text-[11px] text-[#2563EB] hover:underline">
                Forgot password?
              </a>
            </div>
            <Input
              type="password"
              placeholder="••••••••••••"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
            />
          </div>

          <div className="flex items-center gap-2 pt-1">
            <input
              type="checkbox"
              id="remember"
              defaultChecked
              className="w-3.5 h-3.5 rounded border-[#E5E7EB] text-[#2563EB] focus:ring-[#2563EB]"
            />
            <label htmlFor="remember" className="text-xs text-[#64748B]">
              Remember this workstation
            </label>
          </div>

          <Button
            type="submit"
            variant="primary"
            disabled={loading}
            className="w-full flex items-center justify-center gap-1.5"
          >
            <span>{loading ? "Authenticating..." : "Sign In to Console"}</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </Button>
        </form>

        <div className="relative my-4">
          <div className="absolute inset-0 flex items-center">
            <div className="w-full border-t border-[#F1F5F9]" />
          </div>
          <div className="relative flex justify-center text-[10px] text-[#94A3B8] uppercase">
            <span className="bg-white px-2">or single sign-on</span>
          </div>
        </div>

        <Button
          variant="outline"
          size="sm"
          className="w-full flex items-center justify-center gap-2 text-xs"
          onClick={() => router.push("/")}
        >
          <KeyRound className="w-3.5 h-3.5 text-[#64748B]" />
          <span>Authenticate with Okta / SAML</span>
        </Button>
      </div>

      
      <div className="mt-6 text-center text-[11px] text-[#94A3B8] space-y-1">
        <p>Restricted System &bull; Authorized Personnel Only &bull; Monitored 24/7</p>
        <p>PyTorch Hardware-Accelerated Deep Learning Engine</p>
      </div>
    </div>
  );
}
