import { useEffect, useRef, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import {
  MessageSquare,
  Plus,
  Send,
  Copy,
  Check,
  ChevronDown,
  Trash2,
  Pencil,
  AlertCircle,
  BookOpen,
  CheckCircle,
  Square,
} from 'lucide-react';
import { Header } from '@/components/layout/Header';
import { Button } from '@/components/ui/Button';
import { Spinner } from '@/components/ui/Spinner';
import { ConfirmDialog } from '@/components/ui/Dialog';
import { useToast } from '@/components/ui/Toast';
import { useConversation } from '@/hooks/useConversation';
import { useAppShellContext } from '@/hooks/useOutletContext';
import type { Conversation, Message, SourceCitation } from '@/types';
import { formatScore } from '@/lib/utils';

function SourceCard({ source }: { source: SourceCitation }) {
  const [expanded, setExpanded] = useState(false);
  return (
    <div className="border border-gray-100 rounded-lg overflow-hidden text-xs">
      <button
        onClick={() => setExpanded((v) => !v)}
        className="w-full flex items-center justify-between px-3 py-2 bg-gray-50 hover:bg-gray-100 transition-colors text-left"
      >
        <div className="flex items-center gap-2 min-w-0">
          <BookOpen className="h-3.5 w-3.5 text-indigo-500 shrink-0" />
          <span className="font-medium text-gray-700 truncate">{source.document_name}</span>
          {source.page_number !== null && (
            <span className="text-gray-400 shrink-0">p.{source.page_number}</span>
          )}
        </div>
        <div className="flex items-center gap-2 shrink-0 ml-2">
          <span className="text-indigo-600 font-medium">{formatScore(source.relevance_score)}</span>
          <ChevronDown
            className={`h-3 w-3 text-gray-400 transition-transform ${expanded ? 'rotate-180' : ''}`}
          />
        </div>
      </button>
      {expanded && (
        <div className="px-3 py-2 bg-white border-t border-gray-100">
          <p className="text-gray-600 leading-relaxed">{source.excerpt}</p>
        </div>
      )}
    </div>
  );
}

function MessageBubble({ message }: { message: Message }) {
  const [copied, setCopied] = useState(false);
  const [sourcesExpanded, setSourcesExpanded] = useState(false);

  const copyToClipboard = async () => {
    await navigator.clipboard.writeText(message.content);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const isAssistant = message.role === 'assistant';
  const hasSources = isAssistant && message.sources && message.sources.length > 0;

  return (
    <article
      className={`flex ${isAssistant ? 'justify-start' : 'justify-end'}`}
      aria-busy={message.streaming ? true : undefined}
    >
      <div className={`max-w-[85%] sm:max-w-[75%] ${isAssistant ? 'order-1' : ''}`}>
        {/* Bubble */}
        <div
          className={`rounded-2xl px-4 py-3 ${
            isAssistant
              ? 'bg-white border border-gray-200 text-gray-900 rounded-tl-sm'
              : 'bg-indigo-600 text-white rounded-tr-sm'
          }`}
        >
          {message.streaming && !message.content ? (
            <TypingDots />
          ) : (
            <p className="text-sm leading-relaxed whitespace-pre-wrap">
              {message.content}
              {message.streaming && (
                <span
                  className="inline-block w-1.5 h-4 ml-0.5 -mb-0.5 bg-indigo-400 animate-pulse rounded-sm"
                  aria-hidden="true"
                />
              )}
            </p>
          )}
        </div>

        {/* Assistant actions (hidden until the answer is complete) */}
        {isAssistant && !message.streaming && (
          <div className="flex items-center gap-2 mt-1.5 px-1">
            {message.stopped && (
              <span className="text-xs font-medium text-amber-600">Stopped</span>
            )}
            <button
              onClick={copyToClipboard}
              className="flex items-center gap-1 text-xs text-gray-400 hover:text-gray-600 transition-colors"
              aria-label="Copy message"
            >
              {copied ? (
                <><Check className="h-3 w-3 text-green-500" /><span className="text-green-500">Copied</span></>
              ) : (
                <><Copy className="h-3 w-3" /><span>Copy</span></>
              )}
            </button>

            {hasSources && (
              <button
                onClick={() => setSourcesExpanded((v) => !v)}
                className="flex items-center gap-1 text-xs text-indigo-500 hover:text-indigo-700 transition-colors"
                aria-expanded={sourcesExpanded}
              >
                <BookOpen className="h-3 w-3" />
                <span>{message.sources!.length} source{message.sources!.length !== 1 ? 's' : ''}</span>
                <ChevronDown className={`h-3 w-3 transition-transform ${sourcesExpanded ? 'rotate-180' : ''}`} />
              </button>
            )}
          </div>
        )}

        {/* Source citations */}
        {hasSources && sourcesExpanded && (
          <div className="mt-2 space-y-1.5">
            {message.sources!.map((src, i) => (
              <SourceCard key={`${src.document_id}-${i}`} source={src} />
            ))}
          </div>
        )}
      </div>
    </article>
  );
}

function TypingDots() {
  return (
    <div className="flex items-center gap-1 h-5" role="status" aria-label="Assistant is typing">
      <span className="h-2 w-2 bg-gray-400 rounded-full animate-bounce [animation-delay:-0.3s]" />
      <span className="h-2 w-2 bg-gray-400 rounded-full animate-bounce [animation-delay:-0.15s]" />
      <span className="h-2 w-2 bg-gray-400 rounded-full animate-bounce" />
    </div>
  );
}

function ConversationItem({
  conv,
  active,
  onSelect,
  onRename,
  onDelete,
}: {
  conv: Conversation;
  active: boolean;
  onSelect: () => void;
  onRename: (title: string) => void;
  onDelete: () => void;
}) {
  const [editing, setEditing] = useState(false);
  const [editValue, setEditValue] = useState(conv.title);
  const inputRef = useRef<HTMLInputElement>(null);

  const commitRename = () => {
    const val = editValue.trim();
    if (val && val !== conv.title) onRename(val);
    setEditing(false);
  };

  return (
    <li
      className={`group flex items-center gap-2 px-3 py-2.5 rounded-lg cursor-pointer transition-colors ${
        active ? 'bg-indigo-600/20 text-indigo-100' : 'text-slate-300 hover:bg-slate-700/50'
      }`}
      onClick={() => { if (!editing) onSelect(); }}
    >
      <MessageSquare className="h-4 w-4 shrink-0 opacity-60" />
      {editing ? (
        <input
          ref={inputRef}
          value={editValue}
          onChange={(e) => setEditValue(e.target.value)}
          onBlur={commitRename}
          onKeyDown={(e) => {
            if (e.key === 'Enter') commitRename();
            if (e.key === 'Escape') { setEditing(false); setEditValue(conv.title); }
          }}
          className="flex-1 bg-transparent text-xs outline-none border-b border-indigo-400 text-white"
          autoFocus
          onClick={(e) => e.stopPropagation()}
          aria-label="Rename conversation"
        />
      ) : (
        <span className="flex-1 text-xs truncate">{conv.title}</span>
      )}
      {!editing && (
        <div className="hidden group-hover:flex items-center gap-1 shrink-0">
          <button
            onClick={(e) => { e.stopPropagation(); setEditing(true); setEditValue(conv.title); }}
            className="p-1 rounded hover:bg-slate-600 text-slate-400 hover:text-white transition-colors"
            aria-label="Rename"
          >
            <Pencil className="h-3 w-3" />
          </button>
          <button
            onClick={(e) => { e.stopPropagation(); onDelete(); }}
            className="p-1 rounded hover:bg-slate-600 text-slate-400 hover:text-red-300 transition-colors"
            aria-label="Delete"
          >
            <Trash2 className="h-3 w-3" />
          </button>
        </div>
      )}
    </li>
  );
}

export function ChatPage() {
  const { conversationId } = useParams<{ conversationId?: string }>();
  const navigate = useNavigate();
  const toast = useToast();
  const { onMenuClick } = useAppShellContext();

  const {
    conversations,
    loadingConversations,
    messages,
    loadingMessages,
    sending,
    sendError,
    activeConversationId,
    loadMessages,
    sendMessage,
    stopGenerating,
    renameConversation,
    deleteConversation,
    setActiveConversationId,
  } = useConversation(conversationId);

  const [question, setQuestion] = useState('');
  const [deleteTarget, setDeleteTarget] = useState<Conversation | null>(null);
  const [deleting, setDeleting] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  // Scroll to bottom when messages change. While tokens stream in, jump instead of
  // animating, so the smooth scroll doesn't restart on every token.
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: sending ? 'auto' : 'smooth' });
  }, [messages, sending]);

  // Navigate when conversation is created/selected
  useEffect(() => {
    if (activeConversationId && activeConversationId !== conversationId) {
      navigate(`/chat/${activeConversationId}`, { replace: true });
    }
  }, [activeConversationId, conversationId, navigate]);

  const handleSend = async () => {
    const q = question.trim();
    if (!q || sending) return;
    setQuestion('');
    try {
      await sendMessage(q, conversationId);
    } catch {
      // error is set in hook state
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      void handleSend();
    }
  };

  const handleSelectConversation = (id: string) => {
    setActiveConversationId(id);
    void loadMessages(id);
    navigate(`/chat/${id}`);
  };

  const handleNewConversation = () => {
    setActiveConversationId(null);
    navigate('/chat');
  };

  const handleDelete = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await deleteConversation(deleteTarget.id);
      toast.success('Conversation deleted');
      setDeleteTarget(null);
      if (conversationId === deleteTarget.id) navigate('/chat');
    } catch {
      toast.error('Failed to delete conversation');
    } finally {
      setDeleting(false);
    }
  };

  const handleRename = async (id: string, title: string) => {
    try {
      await renameConversation(id, title);
    } catch {
      toast.error('Failed to rename conversation');
    }
  };

  return (
    <>
      <Header title="Chat" onMenuClick={onMenuClick} />

      <div className="flex h-[calc(100vh-57px)] overflow-hidden">
        {/* Conversation sidebar */}
        <aside className="hidden lg:flex w-64 flex-col border-r border-gray-200 bg-slate-900 overflow-hidden">
          <div className="p-3 border-b border-slate-700/50">
            <Button
              variant="secondary"
              size="sm"
              className="w-full bg-slate-800 border-slate-600 text-slate-200 hover:bg-slate-700"
              icon={<Plus className="h-4 w-4" />}
              onClick={handleNewConversation}
            >
              New conversation
            </Button>
          </div>

          <nav className="flex-1 overflow-y-auto p-2" aria-label="Conversations">
            {loadingConversations ? (
              <div className="flex justify-center py-8">
                <Spinner size="sm" className="text-slate-400" />
              </div>
            ) : conversations.length === 0 ? (
              <p className="text-xs text-slate-500 text-center py-6 px-3">
                No conversations yet. Start a new one!
              </p>
            ) : (
              <ul className="space-y-0.5">
                {conversations.map((conv) => (
                  <ConversationItem
                    key={conv.id}
                    conv={conv}
                    active={conv.id === activeConversationId}
                    onSelect={() => handleSelectConversation(conv.id)}
                    onRename={(title) => void handleRename(conv.id, title)}
                    onDelete={() => setDeleteTarget(conv)}
                  />
                ))}
              </ul>
            )}
          </nav>
        </aside>

        {/* Chat area */}
        <div className="flex flex-1 flex-col min-w-0">
          {/* Messages */}
          <section
            className="flex-1 overflow-y-auto px-4 py-6 space-y-4"
            aria-label="Conversation messages"
          >
            {loadingMessages ? (
              <div className="flex justify-center py-16">
                <Spinner size="lg" className="text-indigo-600" />
              </div>
            ) : messages.length === 0 ? (
              <div className="flex flex-col items-center justify-center h-full py-16 text-center">
                <div className="rounded-full bg-indigo-50 p-4 mb-4">
                  <MessageSquare className="h-8 w-8 text-indigo-500" />
                </div>
                <h2 className="text-base font-semibold text-gray-900">
                  Ask your knowledge base
                </h2>
                <p className="mt-2 text-sm text-gray-500 max-w-sm">
                  Ask a question and KnowledgeAI will search your uploaded documents for relevant answers with source citations.
                </p>
                <div className="mt-4 flex items-center gap-2 text-xs text-gray-400">
                  <CheckCircle className="h-3.5 w-3.5 text-green-500" />
                  <span>Answers are grounded in your documents</span>
                </div>
              </div>
            ) : (
              messages.map((msg) => (
                <MessageBubble key={msg.id} message={msg} />
              ))
            )}

            {sendError && (
              <div className="flex items-start gap-3 rounded-xl border border-red-200 bg-red-50 p-4 max-w-lg">
                <AlertCircle className="h-5 w-5 text-red-500 shrink-0" />
                <div>
                  <p className="text-sm font-medium text-red-800">Failed to get a response</p>
                  <p className="text-xs text-red-600 mt-0.5">{sendError}</p>
                </div>
              </div>
            )}

            <div ref={messagesEndRef} />
          </section>

          {/* Composer */}
          <div className="border-t border-gray-200 bg-white px-4 py-4">
            <div className="flex items-end gap-3 max-w-4xl mx-auto">
              <div className="flex-1 relative">
                <label htmlFor="chat-input" className="sr-only">
                  Ask a question
                </label>
                <textarea
                  ref={textareaRef}
                  id="chat-input"
                  rows={1}
                  value={question}
                  onChange={(e) => setQuestion(e.target.value)}
                  onKeyDown={handleKeyDown}
                  placeholder="Ask a question about your documents… (Enter to send, Shift+Enter for newline)"
                  disabled={sending}
                  className="
                    w-full resize-none rounded-xl border border-gray-300 bg-white px-4 py-3 pr-12
                    text-sm text-gray-900 placeholder:text-gray-400
                    focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent
                    disabled:opacity-50 disabled:cursor-not-allowed
                    max-h-32 overflow-y-auto
                  "
                  style={{ minHeight: '46px' }}
                  onInput={(e) => {
                    // Auto-expand textarea
                    const el = e.currentTarget;
                    el.style.height = 'auto';
                    el.style.height = `${Math.min(el.scrollHeight, 128)}px`;
                  }}
                />
              </div>
              {sending ? (
                <Button
                  variant="secondary"
                  onClick={stopGenerating}
                  icon={<Square className="h-4 w-4 fill-current" />}
                  aria-label="Stop generating"
                >
                  Stop
                </Button>
              ) : (
                <Button
                  onClick={handleSend}
                  disabled={!question.trim()}
                  icon={<Send className="h-4 w-4" />}
                  aria-label="Send message"
                >
                  Send
                </Button>
              )}
            </div>
          </div>
        </div>
      </div>

      <ConfirmDialog
        open={!!deleteTarget}
        onClose={() => setDeleteTarget(null)}
        onConfirm={handleDelete}
        title="Delete conversation"
        description={`Delete "${deleteTarget?.title}"? All messages will be permanently removed.`}
        confirmLabel="Delete"
        loading={deleting}
      />
    </>
  );
}
