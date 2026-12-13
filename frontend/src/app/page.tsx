"use client";

import React from "react";
import { MotionConfig } from "motion/react";

import { CapabilitiesSection } from "@/components/landing/capabilities-section";
import { EvidenceQualitySection } from "@/components/landing/evidence-quality-section";
import { FinalCtaAndFooter } from "@/components/landing/final-cta-footer";
import { HeroSection } from "@/components/landing/hero-section";
import { MultiAgentSection } from "@/components/landing/multi-agent-section";
import { LandingNavbar } from "@/components/landing/navbar";
import { ProductShowcaseSection } from "@/components/landing/product-showcase-section";
import { SecurityGovernanceSection } from "@/components/landing/security-governance-section";
import { TrustPhilosophySection } from "@/components/landing/trust-philosophy";
import { WorkflowSection } from "@/components/landing/workflow-section";

export default function HomePage(): React.JSX.Element {
  return (
    <MotionConfig reducedMotion="user">
      <div className="min-h-screen bg-[#FAF9F6] text-[#141517] dark:bg-background dark:text-foreground">
        <LandingNavbar />
        <main>
          <HeroSection />
          <TrustPhilosophySection />
          <CapabilitiesSection />
          <WorkflowSection />
          <MultiAgentSection />
          <EvidenceQualitySection />
          <ProductShowcaseSection />
          <SecurityGovernanceSection />
        </main>
        <FinalCtaAndFooter />
      </div>
    </MotionConfig>
  );
}
