/* eslint-disable react-refresh/only-export-components -- test helpers intentionally share this file */
import { type ReactElement } from 'react';
import { render, type RenderOptions } from '@testing-library/react';
import { MemoryRouter, Routes, Route } from 'react-router-dom';
import { ToastProvider } from '@/components/ui/Toast';

// Minimal outlet context for pages that call useAppShellContext()
const mockOutletContext = { onMenuClick: () => {} };

function AllProviders({ children }: { children: React.ReactNode }) {
  return (
    <ToastProvider>
      <MemoryRouter>
        <Routes>
          <Route
            path="*"
            element={
               
              <OutletContextWrapper context={mockOutletContext}>
                {children}
              </OutletContextWrapper>
            }
          />
        </Routes>
      </MemoryRouter>
    </ToastProvider>
  );
}

// Provide outlet context manually since components use useOutletContext
function OutletContextWrapper({
  children,
  context,
}: {
  children: React.ReactNode;
  context: Record<string, unknown>;
}) {
  // We use a simple workaround: mock the hook via vi.mock in tests that need it,
  // or wrap with a custom outlet context provider.
  // For simplicity, the tests mock useAppShellContext at the module level.
  void context;
  return <>{children}</>;
}

export function renderWithProviders(
  ui: ReactElement,
  options?: Omit<RenderOptions, 'wrapper'>,
) {
  return render(ui, { wrapper: AllProviders, ...options });
}
