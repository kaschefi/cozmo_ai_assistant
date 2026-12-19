import React from 'react';
import { useTheme } from '../../context/ThemeContext';
import { ConstellationFieldBackground } from './ConstellationFieldBackground';
import { GoldVeinsBackground } from './GoldVeinsBackground';
import { ParticleDriftBackground } from './ParticleDriftBackground';

export interface ThemeBackdropProps {
  /** Whether to render the floating warm ambient glow orbs for the Royal theme. */
  showRoyalOrbs?: boolean;
  /** CSS dot color for the IT theme digital dot-matrix overlay. */
  itDotColor?: string;
}

/**
 * Shared dynamic theme gradient, interactive shader canvas, and dot-matrix overlay.
 * Replaces copy-pasted backdrop shells across Landing, Cozmo, and Bachelor Thesis pages.
 */
export const ThemeBackdrop: React.FC<ThemeBackdropProps> = ({
  showRoyalOrbs = false,
  itDotColor = 'rgba(18, 165, 116, 0.6)',
}) => {
  const { theme } = useTheme();
  const isBlackIce = theme === 'black-ice';
  const isRoyal = theme === 'royal';
  const isIT = theme === 'it';

  const gradient = isBlackIce
    ? `
      radial-gradient(ellipse 90% 60% at 70% 30%, rgba(0, 243, 255, 0.12) 0%, rgba(8, 60, 77, 0.22) 35%, transparent 75%),
      radial-gradient(ellipse 60% 80% at 20% 80%, rgba(0, 243, 255, 0.06) 0%, rgba(6, 30, 42, 0.3) 40%, transparent 80%),
      linear-gradient(135deg, #020407 0%, #03080e 25%, #05141f 55%, #082836 85%, #061c27 100%)
    `
    : isRoyal
      ? `
      radial-gradient(ellipse 80% 60% at 75% 25%, rgba(212, 175, 55, 0.08) 0%, rgba(30, 25, 15, 0.25) 40%, transparent 75%),
      radial-gradient(ellipse 60% 70% at 25% 75%, rgba(255, 215, 0, 0.05) 0%, rgba(18, 16, 12, 0.3) 45%, transparent 80%),
      linear-gradient(135deg, #030407 0%, #06070b 30%, #0a0c12 65%, #020305 100%)
    `
      : isIT
        ? 'linear-gradient(180deg, #020503 0%, #030805 50%, #010402 100%)'
        : 'linear-gradient(180deg, #030407 0%, #05060a 50%, #020305 100%)';

  const dotImage = isBlackIce
    ? 'radial-gradient(circle, #00f3ff 1px, transparent 1px)'
    : isRoyal
      ? 'radial-gradient(circle, rgba(212, 175, 55, 0.6) 1px, transparent 1px)'
      : isIT
        ? `radial-gradient(circle, ${itDotColor} 1px, transparent 1px)`
        : 'radial-gradient(circle, rgba(255, 255, 255, 0.4) 1px, transparent 1px)';

  return (
    <>
      <div
        className="fixed inset-0 pointer-events-none z-0 transition-opacity duration-700"
        style={{ background: gradient }}
      />

      {isBlackIce && <ConstellationFieldBackground className="fixed inset-0 pointer-events-none z-0" />}
      {isRoyal && <GoldVeinsBackground className="fixed inset-0 pointer-events-none z-0" />}
      {isIT && <ParticleDriftBackground className="fixed inset-0 pointer-events-none z-0" />}

      {showRoyalOrbs && isRoyal && (
        <>
          <div
            className="fixed top-1/4 right-[12%] w-[520px] h-[520px] rounded-full blur-[160px] pointer-events-none z-[2] opacity-30 animate-pulse"
            style={{ backgroundColor: 'rgba(212, 175, 55, 0.12)', animationDuration: '7s' }}
          />
          <div
            className="fixed bottom-1/4 left-[8%] w-[480px] h-[480px] rounded-full blur-[150px] pointer-events-none z-[2] opacity-20"
            style={{ backgroundColor: 'rgba(255, 215, 0, 0.08)' }}
          />
        </>
      )}

      <div
        className="fixed inset-0 pointer-events-none opacity-[0.035] z-[3]"
        style={{
          backgroundImage: dotImage,
          backgroundSize: '28px 28px',
        }}
      />
    </>
  );
};

export default ThemeBackdrop;
