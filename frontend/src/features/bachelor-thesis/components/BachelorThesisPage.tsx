import React, { useState, useMemo } from 'react';
import Header from '../../../shared/components/layout/Header';
import { ThemeBackdrop } from '../../../shared/components/backgrounds';
import {
  type PhaseId,
  type ToolCount,
  MODEL_DISPLAY_ORDER,
  MODEL_METADATA,
  getFilteredBenchmarkRecords,
  getModelScalabilityTrajectories,
  getCrossPhaseTrajectories
} from '../data/routerBenchmarkData';
import { RouterBarChart } from './RouterBarChart';
import { BenchmarkControlBar } from './BenchmarkControlBar';
import { RouterScalabilityLineChart } from './RouterScalabilityLineChart';
import { ScalabilityControlBar } from './ScalabilityControlBar';
import { BachelorThesisHero } from './BachelorThesisHero';

export interface BachelorThesisPageProps {
  onBackToLanding?: () => void;
  onStartChat?: () => void;
}

/**
 * Bachelor Thesis - Router Model Benchmarks Page
 *
 * Dedicated evaluation platform presenting empirical benchmarks, token consumption,
 * latency, and routing accuracy across scaling tool sets (20 to 100 tools)
 * for the Moka AI Assistant bachelor thesis project.
 */
export const BachelorThesisPage: React.FC<BachelorThesisPageProps> = () => {
  // Benchmark Interactive Filter State (defaults to Phase 3 and 20 Tools per reference image)
  const [selectedPhase, setSelectedPhase] = useState<PhaseId>('phase3');
  const [selectedToolCount, setSelectedToolCount] = useState<ToolCount>(20);
  const [activeModels, setActiveModels] = useState<Set<string>>(
    () => new Set(MODEL_DISPLAY_ORDER)
  );

  // Default to publication view (matplotlib white) as requested to match the uploaded screenshot
  const [isChartDarkMode, setIsChartDarkMode] = useState<boolean>(true);

  // Filter records dynamically based on active phase, tool count, and selected models
  const filteredRecords = useMemo(() => {
    return getFilteredBenchmarkRecords(selectedPhase, selectedToolCount, activeModels);
  }, [selectedPhase, selectedToolCount, activeModels]);

  // Model selection handlers
  const handleToggleModel = (modelId: string) => {
    setActiveModels((prev) => {
      const next = new Set(prev);
      if (next.has(modelId)) {
        next.delete(modelId);
      } else {
        next.add(modelId);
      }
      return next;
    });
  };

  const handleSelectAllModels = () => {
    setActiveModels(new Set(MODEL_DISPLAY_ORDER));
  };

  const handleDeselectAllModels = () => {
    setActiveModels(new Set());
  };

  // Section 2: Scalability Line Chart state & trajectories
  const [lineChartPhase, setLineChartPhase] = useState<PhaseId>('phase3');
  const [lineChartActiveModels, setLineChartActiveModels] = useState<Set<string>>(
    () => new Set(MODEL_DISPLAY_ORDER)
  );
  const [lineChartLatencyMetric, setLineChartLatencyMetric] = useState<'mean' | 'p50'>('mean');
  const [isLineChartDarkMode, setIsLineChartDarkMode] = useState<boolean>(true);

  // Cross-Phase Comparison State (comparing 1 model across Phase 1 vs Phase 2 vs Phase 3)
  const [isCrossPhaseMode, setIsCrossPhaseMode] = useState<boolean>(false);
  const [crossPhaseModel, setCrossPhaseModel] = useState<string>('2-L-Laya-TopK');

  const scalabilityTrajectories = useMemo(() => {
    if (isCrossPhaseMode) {
      return getCrossPhaseTrajectories(crossPhaseModel);
    }
    return getModelScalabilityTrajectories(lineChartPhase, lineChartActiveModels);
  }, [isCrossPhaseMode, crossPhaseModel, lineChartPhase, lineChartActiveModels]);

  const handleToggleLineModel = (modelId: string) => {
    setLineChartActiveModels((prev) => {
      const next = new Set(prev);
      if (next.has(modelId)) {
        next.delete(modelId);
      } else {
        next.add(modelId);
      }
      return next;
    });
  };

  const handleSelectAllLineModels = () => {
    setLineChartActiveModels(new Set(MODEL_DISPLAY_ORDER));
  };

  const handleDeselectAllLineModels = () => {
    setLineChartActiveModels(new Set());
  };

  // KPI Quick Highlights for active selection
  const kpis = useMemo(() => {
    if (filteredRecords.length === 0) return null;
    const sortedByAcc = [...filteredRecords].sort((a, b) => b.accuracy - a.accuracy);
    const sortedByMean = [...filteredRecords].sort((a, b) => a.meanLatencyMs - b.meanLatencyMs);
    const zeroTokenCount = filteredRecords.filter((r) => r.totalTokens === 0).length;
    const baseline = filteredRecords.find((r) => r.modelId === 'Baseline-LLM');

    return {
      bestAccuracy: sortedByAcc[0],
      lowestMeanModel: sortedByMean[0],
      zeroTokenRouters: zeroTokenCount,
      baselineModel: baseline
    };
  }, [filteredRecords]);

  return (
    <div className="relative min-h-screen w-full bg-[#03060a] text-slate-100 overflow-x-hidden select-none font-sans">
      <ThemeBackdrop itDotColor="rgba(0, 255, 102, 0.6)" />

      {/* 1. Global Navigation Header */}
      <Header defaultActive="bachelor-thesis" />

      {/* 2. Main Page Content */}
      <main className="relative z-10 w-full max-w-7xl mx-auto px-6 md:px-10 pt-24 md:pt-28 pb-28 flex flex-col gap-16">

        {/* Redesigned Publication-Grade Hero Section */}
        <BachelorThesisHero
          selectedPhase={selectedPhase}
          selectedToolCount={selectedToolCount}
          kpis={kpis}
        />

        {/* =========================================================================
            SECTION 1: COMPARATIVE HORIZONTAL BAR CHART
           ========================================================================= */}
        <section id="single-scale-benchmark" className="flex flex-col gap-5 scroll-mt-28">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2.5">
              <div
                className="w-2.5 h-2.5 rounded-full"
                style={{ backgroundColor: 'var(--brand-primary)' }}
              />
              <h2 className="text-lg md:text-xl font-bold text-white tracking-wide">
                Single-Scale Comparative Benchmark
              </h2>
            </div>
            <span className="text-xs font-mono text-slate-400">
              Showing {filteredRecords.length} Active Models
            </span>
          </div>

          {/* 3-Panel Horizontal Bar Chart */}
          <RouterBarChart
            records={filteredRecords}
            phase={selectedPhase}
            numTools={selectedToolCount}
            isDarkMode={isChartDarkMode}
          />

          {/* Interactive Controls Bar Directly Under the Chart */}
          <BenchmarkControlBar
            selectedPhase={selectedPhase}
            onSelectPhase={setSelectedPhase}
            selectedToolCount={selectedToolCount}
            onSelectToolCount={setSelectedToolCount}
            activeModels={activeModels}
            onToggleModel={handleToggleModel}
            onSelectAllModels={handleSelectAllModels}
            onDeselectAllModels={handleDeselectAllModels}
            isDarkMode={isChartDarkMode}
            onToggleDarkMode={() => setIsChartDarkMode(!isChartDarkMode)}
          />
        </section>

        {/* =========================================================================
            SECTION 2: 4-PANEL SCALABILITY LINE CHART (20 → 100 TOOLS)
           ========================================================================= */}
        <section id="scalability-trajectories" className="mt-8 pt-8 border-t border-white/[0.08] flex flex-col gap-5 scroll-mt-28">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2.5">
              <div
                className="w-2.5 h-2.5 rounded-full"
                style={{ backgroundColor: 'var(--brand-light)' }}
              />
              <h2 className="text-lg md:text-xl font-bold text-white tracking-wide">
                Multi-Scale Scalability Trajectories
              </h2>
            </div>
            <span className="text-xs font-mono text-purple-400/90">
              {isCrossPhaseMode
                ? `Comparing ${MODEL_METADATA[crossPhaseModel]?.label || crossPhaseModel} (Phase 1 vs 2 vs 3)`
                : `Comparing ${scalabilityTrajectories.length} Model Trajectories (20 → 100 Tools)`}
            </span>
          </div>

          {/* 4-Panel Line Chart Component */}
          <RouterScalabilityLineChart
            trajectories={scalabilityTrajectories}
            phase={lineChartPhase}
            latencyMetric={lineChartLatencyMetric}
            isDarkMode={isLineChartDarkMode}
            comparisonMode={isCrossPhaseMode ? 'phases' : 'models'}
            comparedModelId={crossPhaseModel}
            comparedModelName={MODEL_METADATA[crossPhaseModel]?.label || crossPhaseModel}
          />

          {/* Interactive Controls Bar for Line Chart */}
          <ScalabilityControlBar
            selectedPhase={lineChartPhase}
            onSelectPhase={setLineChartPhase}
            activeModels={lineChartActiveModels}
            onToggleModel={handleToggleLineModel}
            onSelectAllModels={handleSelectAllLineModels}
            onDeselectAllModels={handleDeselectAllLineModels}
            latencyMetric={lineChartLatencyMetric}
            onSelectLatencyMetric={setLineChartLatencyMetric}
            isDarkMode={isLineChartDarkMode}
            onToggleDarkMode={() => setIsLineChartDarkMode(!isLineChartDarkMode)}
            isCrossPhaseMode={isCrossPhaseMode}
            onToggleCrossPhaseMode={() => setIsCrossPhaseMode(!isCrossPhaseMode)}
            crossPhaseModel={crossPhaseModel}
            onSelectCrossPhaseModel={setCrossPhaseModel}
          />
        </section>

      </main>
    </div>
  );
};

export default BachelorThesisPage;
