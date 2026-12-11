import { useOutletContext } from 'react-router-dom';

interface AppShellContext {
  onMenuClick: () => void;
}

export function useAppShellContext(): AppShellContext {
  return useOutletContext<AppShellContext>();
}
