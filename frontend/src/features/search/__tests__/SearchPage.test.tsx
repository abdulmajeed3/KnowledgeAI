import { describe, expect, it, vi } from 'vitest';
import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { renderWithProviders } from '@/test/utils';
import { SearchPage } from '../SearchPage';

vi.mock('@/hooks/useOutletContext', () => ({
  useAppShellContext: () => ({ onMenuClick: vi.fn() }),
}));

describe('SearchPage', () => {
  it('renders page heading', () => {
    renderWithProviders(<SearchPage />);
    expect(screen.getByRole('heading', { name: 'Search' })).toBeInTheDocument();
  });

  it('renders search input', () => {
    renderWithProviders(<SearchPage />);
    expect(screen.getByPlaceholderText(/search your knowledge base/i)).toBeInTheDocument();
  });

  it('shows empty state prompt before any search', () => {
    renderWithProviders(<SearchPage />);
    expect(screen.getByText(/search your knowledge base/i)).toBeInTheDocument();
  });

  it('performs search on form submit', async () => {
    renderWithProviders(<SearchPage />);
    const input = screen.getByPlaceholderText(/search your knowledge base/i);
    await userEvent.type(input, 'authentication');
    const submitBtn = screen.getByRole('button', { name: /search/i });
    await userEvent.click(submitBtn);

    await waitFor(() => {
      expect(screen.getByText('project-spec.pdf')).toBeInTheDocument();
    });
  });

  it('shows semantic search label for semantic results', async () => {
    renderWithProviders(<SearchPage />);
    const input = screen.getByPlaceholderText(/search your knowledge base/i);
    await userEvent.type(input, 'authentication');
    await userEvent.click(screen.getByRole('button', { name: /search/i }));

    await waitFor(() => {
      expect(screen.getByText('Semantic search')).toBeInTheDocument();
    });
  });
});
