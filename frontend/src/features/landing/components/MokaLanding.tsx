import React from 'react';
import Header from '../../../shared/components/layout/Header';
import ProjectIntro from './ProjectIntro';
import FeatureMarquee from './FeatureMarquee';
import TalkSection from './TalkSection';
import { ParticleCanvas, ThemeBackdrop } from '../../../shared/components/backgrounds';
import CozmoSection from './CozmoSection';
import { useTheme } from '../../../shared/context/ThemeContext';

/**
 * MokaLanding component representing the main ecosystem dashboard.
 * Supports:
 * - Clean Obsidian "Default" theme
 * - ThreeUI Constellation Field (Interface Lines) "Black Ice" theme
 * - Liquid Kintsugi 24k Gold Veins "Royal" theme
 * - ThreeUI "Particle Drift" ASCII Cyber Green & Black IT theme
 */
interface MokaLandingProps {
  onStartChat?: () => void;
  onNavigateToCozmo?: () => void;
}

export const MokaLanding: React.FC<MokaLandingProps> = ({ onStartChat, onNavigateToCozmo }) => {
  const { theme } = useTheme();
  const isBlackIce = theme === 'black-ice';
  const isRoyal = theme === 'royal';
  const isIT = theme === 'it';

  return (
    <div className={`relative min-h-[220vh] ${
      isBlackIce ? 'bg-[#020407]' : isRoyal ? 'bg-[#030407]' : isIT ? 'bg-[#020503]' : 'bg-[#030407]'
    } overflow-x-hidden transition-colors duration-700`}>
      <ThemeBackdrop showRoyalOrbs />

      {/* Fixed Sticky Header Bar with Theme Switcher */}
      <Header />

      {/* Fixed canvas on top so glowing particles float effortlessly over the Black Ice backdrop */}
      <ParticleCanvas />

      {/* Fixed dark obsidian vignette overlay for deep contrast & focus */}
      <div 
        className="fixed inset-0 pointer-events-none z-16"
        style={{
          background: 'radial-gradient(circle at 50% 45%, transparent 25%, rgba(2, 4, 7, 0.6) 75%, rgba(2, 4, 7, 0.95) 100%)'
        }}
      />

      {/* Foreground content card that scrolls up */}
      <div className="relative w-full pt-[105vh] pb-32 z-20 pointer-events-auto flex flex-col gap-20">
        {/* Technical Architecture Block (Full-screen width bg) */}
        <ProjectIntro />

        {/* Modular elements wrapper (centered layout) */}
        <div className="w-full max-w-5xl mx-auto px-6 flex flex-col gap-20">
          {/* Infinite scrolling showcase of Cozmo Agent capabilities */}
          <FeatureMarquee />

          {/* Talk Section with target button and orbiting particles */}
          <TalkSection onStartChat={onStartChat} />

          {/* Cozmo Robotics Embodiment Section & Dashboard Invitation */}
          <CozmoSection onNavigateToCozmo={onNavigateToCozmo} />
        </div>
      </div>
    </div>
  );
};

export default MokaLanding;
