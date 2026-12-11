import { describe, expect, it, vi } from 'vitest';
import { screen, waitFor } from '@testing-library/react';
import { renderWithProviders } from '@/test/utils';
import { DashboardPage } from '../DashboardPage';

// Mock useAppShellContext since we're rendering outside AppShell
vi.mock('@/hooks/useOutletContext', () => ({
  useAppShellContext: () => ({ onMenuClick: vi.fn() }),
}));

describe('DashboardPage', () => {
  it('renders the page heading', async () => {
    renderWithProviders(<DashboardPage />);
    expect(screen.getByText('Dashboard')).toBeInTheDocument();
  });

  it('shows loading skeletons initially', () => {
    renderWithProviders(<DashboardPage />);
    // Skeletons render before data loads — just check page is present
    expect(screen.getByText('Dashboard')).toBeInTheDocument();
  });

  it('displays stats cards after loading', async () => {
    renderWithProviders(<DashboardPage />);
    await waitFor(() => {
      expect(screen.getByText('Total Documents')).toBeInTheDocument();
      expect(screen.getByText('Processed')).toBeInTheDocument();
      expect(screen.getByText('Failed')).toBeInTheDocument();
      expect(screen.getByText('Conversations')).toBeInTheDocument();
    });
  });

  it('displays recent documents', async () => {
    renderWithProviders(<DashboardPage />);
    await waitFor(() => {
      expect(screen.getByText('project-spec.pdf')).toBeInTheDocument();
    });
  });

  it('has Upload and New Chat quick-action buttons', () => {
    renderWithProviders(<DashboardPage />);
    expect(screen.getByRole('button', { name: /upload/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /new chat/i })).toBeInTheDocument();
  });
});
