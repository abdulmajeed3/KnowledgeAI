import { useCallback, useEffect, useRef, useState } from 'react';
import { conversations as conversationsApi } from '@/services/api';
import type { Conversation, Message } from '@/types';
import { ApiError } from '@/services/api';

interface UseConversationReturn {
  conversations: Conversation[];
  loadingConversations: boolean;
  conversationsError: string | null;
  messages: Message[];
  loadingMessages: boolean;
  sending: boolean;
  sendError: string | null;
  activeConversationId: string | null;
  loadConversations: () => Promise<void>;
  loadMessages: (conversationId: string) => Promise<void>;
  sendMessage: (question: string, conversationId?: string) => Promise<string>;
  /** Stop the answer that is streaming in; the text received so far is kept. */
  stopGenerating: () => void;
  createConversation: (title?: string) => Promise<Conversation>;
  renameConversation: (id: string, title: string) => Promise<void>;
  deleteConversation: (id: string) => Promise<void>;
  setActiveConversationId: (id: string | null) => void;
}

export function useConversation(initialConversationId?: string): UseConversationReturn {
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [loadingConversations, setLoadingConversations] = useState(true);
  const [conversationsError, setConversationsError] = useState<string | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [loadingMessages, setLoadingMessages] = useState(false);
  const [sending, setSending] = useState(false);
  const [sendError, setSendError] = useState<string | null>(null);
  const [activeConversationId, setActiveConversationId] = useState<string | null>(
    initialConversationId ?? null,
  );

  const loadConversations = useCallback(async () => {
    setLoadingConversations(true);
    setConversationsError(null);
    try {
      const res = await conversationsApi.list();
      setConversations(res.items);
    } catch (err) {
      setConversationsError(err instanceof Error ? err.message : 'Failed to load conversations');
    } finally {
      setLoadingConversations(false);
    }
  }, []);

  const loadMessages = useCallback(async (conversationId: string) => {
    setLoadingMessages(true);
    try {
      const msgs = await conversationsApi.getMessages(conversationId);
      setMessages(msgs);
      setActiveConversationId(conversationId);
    } catch (err) {
      console.error('Failed to load messages:', err);
    } finally {
      setLoadingMessages(false);
    }
  }, []);

  useEffect(() => {
    void loadConversations();
  }, [loadConversations]);

  useEffect(() => {
    if (initialConversationId) {
      void loadMessages(initialConversationId);
    }
  }, [initialConversationId, loadMessages]);

  const abortRef = useRef<AbortController | null>(null);

  // Abort any in-flight answer when the page unmounts.
  useEffect(() => () => abortRef.current?.abort(), []);

  const sendMessage = useCallback(
    async (question: string, conversationId?: string): Promise<string> => {
      setSending(true);
      setSendError(null);

      const targetId = conversationId ?? activeConversationId;
      const userMsgId = crypto.randomUUID();
      const pendingId = `pending-${crypto.randomUUID()}`;
      let streamOpened = false;
      let receivedText = false;

      const updatePending = (update: (m: Message) => Message) =>
        setMessages((prev) => prev.map((m) => (m.id === pendingId ? update(m) : m)));

      const controller = new AbortController();
      abortRef.current = controller;

      let convId = targetId;
      try {
        if (!convId) {
          const conv = await conversationsApi.create();
          convId = conv.id;
          setActiveConversationId(convId);
          setConversations((prev) => [conv, ...prev]);
        }

        const now = new Date().toISOString();
        // Show the question, plus an empty assistant bubble that fills as tokens arrive.
        setMessages((prev) => [
          ...prev,
          {
            id: userMsgId,
            conversation_id: convId!,
            role: 'user',
            content: question,
            sources: null,
            created_at: now,
          },
          {
            id: pendingId,
            conversation_id: convId!,
            role: 'assistant',
            content: '',
            sources: null,
            created_at: now,
            streaming: true,
          },
        ]);

        const response = await conversationsApi.streamMessage(
          convId,
          question,
          {
            onOpen: () => {
              streamOpened = true;
            },
            onSources: (sources) => updatePending((m) => ({ ...m, sources })),
            onToken: (text) => {
              receivedText = true;
              updatePending((m) => ({ ...m, content: m.content + text }));
            },
          },
          controller.signal,
        );

        updatePending((m) => ({
          ...m,
          id: response.message_id,
          content: response.answer,
          sources: response.sources.length > 0 ? response.sources : null,
          streaming: false,
        }));

        void loadConversations();
        return convId;
      } catch (err) {
        if (controller.signal.aborted) {
          // Stopped by the user: keep what arrived. The server saves the same partial answer.
          updatePending((m) => ({ ...m, streaming: false, stopped: true }));
          void loadConversations();
          return convId ?? '';
        }

        if (receivedText) {
          // Failed mid-answer: keep the partial text visible and report the error.
          updatePending((m) => ({ ...m, streaming: false, stopped: true }));
        } else if (streamOpened) {
          // The server saved the question before failing: keep it, drop the empty bubble.
          setMessages((prev) => prev.filter((m) => m.id !== pendingId));
        } else {
          // Rejected before anything was saved: roll back the optimistic messages.
          setMessages((prev) => prev.filter((m) => m.id !== userMsgId && m.id !== pendingId));
        }
        const msg = err instanceof ApiError ? err.detail : 'Failed to send message';
        setSendError(msg);
        throw err;
      } finally {
        if (abortRef.current === controller) abortRef.current = null;
        setSending(false);
      }
    },
    [activeConversationId, loadConversations],
  );

  const stopGenerating = useCallback(() => {
    abortRef.current?.abort();
  }, []);

  const createConversation = useCallback(async (title?: string): Promise<Conversation> => {
    const conv = await conversationsApi.create(title);
    setConversations((prev) => [conv, ...prev]);
    setActiveConversationId(conv.id);
    setMessages([]);
    return conv;
  }, []);

  const renameConversation = useCallback(async (id: string, title: string): Promise<void> => {
    const updated = await conversationsApi.rename(id, title);
    setConversations((prev) => prev.map((c) => (c.id === id ? updated : c)));
  }, []);

  const deleteConversation = useCallback(async (id: string): Promise<void> => {
    await conversationsApi.delete(id);
    setConversations((prev) => prev.filter((c) => c.id !== id));
    if (activeConversationId === id) {
      setActiveConversationId(null);
      setMessages([]);
    }
  }, [activeConversationId]);

  return {
    conversations,
    loadingConversations,
    conversationsError,
    messages,
    loadingMessages,
    sending,
    sendError,
    activeConversationId,
    loadConversations,
    loadMessages,
    sendMessage,
    stopGenerating,
    createConversation,
    renameConversation,
    deleteConversation,
    setActiveConversationId,
  };
}
