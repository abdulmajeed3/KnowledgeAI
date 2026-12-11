import { describe, expect, it, vi } from 'vitest';
import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { renderWithProviders } from '@/test/utils';
import { DocumentsPage } from '../DocumentsPage';

// Mock useAppShellContext since we're rendering outside AppShell
vi.mock('@/hooks/useOutletContext', () => ({
  useAppShellContext: () => ({ onMenuClick: vi.fn() }),
}));

describe('DocumentsPage', () => {
  it('renders page heading', () => {
    renderWithProviders(<DocumentsPage />);
    expect(screen.getByText('Documents')).toBeInTheDocument();
  });

  it('displays document list after loading', async () => {
    renderWithProviders(<DocumentsPage />);
    await waitFor(() => {
      expect(screen.getByText('project-spec.pdf')).toBeInTheDocument();
    });
  });

  it('shows the upload button', () => {
    renderWithProviders(<DocumentsPage />);
    expect(screen.getByRole('button', { name: /upload/i })).toBeInTheDocument();
  });

  it('opens upload dialog when Upload button is clicked', async () => {
    renderWithProviders(<DocumentsPage />);
    const uploadBtn = screen.getByRole('button', { name: /upload/i });
    await userEvent.click(uploadBtn);
    expect(screen.getByRole('dialog')).toBeInTheDocument();
    expect(screen.getByText('Upload Document')).toBeInTheDocument();
  });

  it('renders search input', () => {
    renderWithProviders(<DocumentsPage />);
    expect(screen.getByPlaceholderText(/search documents/i)).toBeInTheDocument();
  });

  it('shows status badge for document', async () => {
    renderWithProviders(<DocumentsPage />);
    await waitFor(() => {
      expect(screen.getByText('Completed')).toBeInTheDocument();
    });
  });
});
