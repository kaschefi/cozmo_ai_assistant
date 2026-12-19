import React, { Suspense, lazy } from 'react';
import { useLocation } from './shared/hooks';
import { clearTabActiveSession } from './shared/utils/sessionStorage';

const MokaLanding = lazy(() =>
  import('./features/landing').then((m) => ({ default: m.MokaLanding }))
);
const ChatInterface = lazy(() =>
  import('./features/chat').then((m) => ({ default: m.ChatInterface }))
);
const CozmoDashboard = lazy(() =>
  import('./features/cozmo').then((m) => ({ default: m.CozmoDashboard }))
);
const BachelorThesisPage = lazy(() =>
  import('./features/bachelor-thesis').then((m) => ({ default: m.BachelorThesisPage }))
);

const RouteFallback: React.FC = () => (
  <div className="min-h-screen w-full flex items-center justify-center bg-[#030407]">
    <div className="w-7 h-7 rounded-full border-2 border-white/60 border-t-transparent animate-spin" />
  </div>
);

/**
 * Main App component.
 * Manages lazy-loaded routing dynamically based on URL pathnames.
 */
export const App: React.FC = () => {
  const [path, navigate] = useLocation();

  const renderRoute = () => {
    if (path === '/cozmo' || path === '/cozmo/') {
      return (
        <CozmoDashboard
          onBackToChat={() => navigate('/chat')}
          onBackToLanding={() => {
            clearTabActiveSession();
            navigate('/');
          }}
        />
      );
    }

    if (path === '/bachelor-thesis' || path === '/bachelor-thesis/' || path === '/thesis' || path === '/thesis/') {
      return (
        <BachelorThesisPage
          onBackToLanding={() => {
            clearTabActiveSession();
            navigate('/');
          }}
          onStartChat={() => {
            clearTabActiveSession();
            navigate('/chat');
          }}
        />
      );
    }

    if (path === '/chat' || path === '/chat/') {
      return (
        <ChatInterface
          onBackToLanding={() => {
            clearTabActiveSession();
            navigate('/');
          }}
        />
      );
    }

    return (
      <MokaLanding
        onStartChat={() => {
          clearTabActiveSession();
          navigate('/chat');
        }}
        onNavigateToCozmo={() => navigate('/cozmo')}
      />
    );
  };

  return <Suspense fallback={<RouteFallback />}>{renderRoute()}</Suspense>;
};

export default App;


