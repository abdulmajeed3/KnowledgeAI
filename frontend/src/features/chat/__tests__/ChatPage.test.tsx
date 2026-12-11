import { describe, expect, it, vi } from 'vitest';
import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http } from 'msw';
import { server } from '@/test/mocks/server';
import { sseResponse } from '@/test/mocks/handlers';
import { renderWithProviders } from '@/test/utils';
import { ChatPage } from '../ChatPage';

vi.mock('@/hooks/useOutletContext', () => ({
  useAppShellContext: () => ({ onMenuClick: vi.fn() }),
}));

describe('ChatPage', () => {
  it('renders page heading', () => {
    renderWithProviders(<ChatPage />);
    expect(screen.getByText('Chat')).toBeInTheDocument();
  });

  it('shows empty state with call-to-action for new conversation', async () => {
    renderWithProviders(<ChatPage />);
    await waitFor(() => {
      expect(screen.getByText(/ask your knowledge base/i)).toBeInTheDocument();
    });
  });

  it('renders message composer textarea', () => {
    renderWithProviders(<ChatPage />);
    expect(screen.getByPlaceholderText(/ask a question/i)).toBeInTheDocument();
  });

  it('disables send button when input is empty', () => {
    renderWithProviders(<ChatPage />);
    const sendBtn = screen.getByRole('button', { name: /send/i });
    expect(sendBtn).toBeDisabled();
  });

  it('renders new conversation button', () => {
    renderWithProviders(<ChatPage />);
    expect(screen.getByRole('button', { name: /new conversation/i })).toBeInTheDocument();
  });

  it('streams the answer into the conversation and shows its sources', async () => {
    const user = userEvent.setup();
    renderWithProviders(<ChatPage />);

    await user.type(screen.getByPlaceholderText(/ask a question/i), 'How does auth work?');
    await user.click(screen.getByRole('button', { name: /send message/i }));

    expect(await screen.findByText('How does auth work?')).toBeInTheDocument();
    expect(
      await screen.findByText(/authentication uses JWT tokens\.\.\./),
    ).toBeInTheDocument();
    expect(await screen.findByRole('button', { name: /1 source/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /send message/i })).toBeInTheDocument();
  });

  it('lets the user stop an answer and keeps the text received so far', async () => {
    server.use(
      http.post('*/api/v1/conversations/:id/messages/stream', () =>
        sseResponse(
          [
            ['sources', { sources: [] }],
            ['token', { content: 'Partial answer so far' }],
          ],
          { keepOpen: true },
        ),
      ),
    );
    const user = userEvent.setup();
    renderWithProviders(<ChatPage />);

    await user.type(screen.getByPlaceholderText(/ask a question/i), 'Explain deployments');
    await user.click(screen.getByRole('button', { name: /send message/i }));

    expect(await screen.findByText(/Partial answer so far/)).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /stop generating/i }));

    expect(await screen.findByText('Stopped')).toBeInTheDocument();
    expect(screen.getByText(/Partial answer so far/)).toBeInTheDocument();
    expect(screen.queryByText(/failed to get a response/i)).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: /send message/i })).toBeInTheDocument();
  });

  it('shows an error and removes the question when the server rejects it', async () => {
    server.use(
      http.post('*/api/v1/conversations/:id/messages/stream', () =>
        Response.json({ detail: 'Question exceeds maximum length.' }, { status: 422 }),
      ),
    );
    const user = userEvent.setup();
    renderWithProviders(<ChatPage />);

    await user.type(screen.getByPlaceholderText(/ask a question/i), 'Too long');
    await user.click(screen.getByRole('button', { name: /send message/i }));

    expect(await screen.findByText('Question exceeds maximum length.')).toBeInTheDocument();
    expect(screen.queryByText('Too long')).not.toBeInTheDocument();
  });
});
