import { useCallback, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Bars3Icon } from '@heroicons/react/24/outline';
import { useAuth } from '../contexts/AuthContext';
import { chatApi, documentsApi, streamMessage } from '../services/api';
import Sidebar from '../components/Sidebar';
import MessageList from '../components/MessageList';
import ChatInput from '../components/ChatInput';
import { groupAttachments } from '../utils/attachments';

export default function ChatPage() {
  const { user } = useAuth();
  const { chatId } = useParams();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [stream, setStream] = useState(null); // the reply currently being generated
  const [sendError, setSendError] = useState(null);

  const { data: chats = [] } = useQuery({
    queryKey: ['chats', user?.id],
    queryFn: async () => {
      const { data } = await chatApi.list(user.id);
      return data;
    },
    enabled: !!user?.id,
  });

  const { data: chatDetail } = useQuery({
    queryKey: ['chat', chatId, user?.id],
    queryFn: async () => {
      const { data } = await chatApi.get(chatId, user.id);
      return data;
    },
    enabled: !!chatId && !!user?.id,
  });

  const { data: documents = [] } = useQuery({
    queryKey: ['documents', chatId],
    queryFn: async () => {
      const { data } = await documentsApi.list(chatId);
      return data.map((doc) =>
        doc.is_image ? { ...doc, imageUrl: documentsApi.imageUrl(doc.id, user.id) } : doc,
      );
    },
    enabled: !!chatId,
  });

  const createChatMutation = useMutation({
    mutationFn: () => chatApi.create({ user_id: user.id }),
    onSuccess: ({ data }) => {
      queryClient.invalidateQueries({ queryKey: ['chats'] });
      navigate(`/chat/${data.id}`);
    },
  });

  const deleteChatMutation = useMutation({
    mutationFn: (id) => chatApi.delete(id, user.id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['chats'] });
      navigate('/chat');
    },
  });

  const uploadMutation = useMutation({
    mutationFn: ({ id, file }) => chatApi.upload(id, user.id, file),
    onMutate: () => setSendError(null),
    onSuccess: (_, { id }) => {
      queryClient.invalidateQueries({ queryKey: ['documents', id] });
    },
    onError: (err, { id }) => {
      setSendError({ chatId: id, message: err.response?.data?.detail || 'Upload failed' });
    },
  });

  const handleNewChat = useCallback(() => {
    createChatMutation.mutate();
    setSidebarOpen(false);
  }, [createChatMutation]);

  const handleSelectChat = (id) => {
    navigate(`/chat/${id}`);
    setSidebarOpen(false);
  };

  const sendMessage = async (id, content, history, attachments) => {
    setSendError(null);
    setStream({
      chatId: id,
      history,
      question: content,
      attachments,
      reply: { content: '' },
      status: null,
    });
    const update = (change) => setStream((s) => ({ ...s, ...change(s) }));

    try {
      await streamMessage(id, { user_id: user.id, content }, (event, data) => {
        if (event === 'status') {
          // "tools" only says a tool is running; keep the more specific label already shown.
          if (data.node !== 'tools') update(() => ({ status: data.node }));
        } else if (event === 'reset') {
          update(() => ({ reply: { content: '' } }));
        } else if (event === 'token') {
          update((s) => ({ reply: { content: s.reply.content + data.text } }));
        } else if (event === 'done') {
          // The verified answer replaces whatever was streamed.
          update(() => ({
            status: null,
            reply: { content: data.answer, sources: data.sources, confidence: data.confidence },
          }));
        }
      });
    } catch (err) {
      setSendError({ chatId: id, message: err.message });
    } finally {
      await queryClient.invalidateQueries({ queryKey: ['chat', id] });
      queryClient.invalidateQueries({ queryKey: ['chats'] });
      setStream(null);
    }
  };

  // Until the messages have loaded we can't tell which documents were already sent.
  const saved = chatId && chatDetail
    ? groupAttachments(chatDetail.messages, documents)
    : { messages: [], pending: [] };

  const handleSend = (content) => {
    if (!chatId) {
      createChatMutation.mutate(undefined, {
        onSuccess: ({ data }) => sendMessage(data.id, content, [], []),
      });
      return;
    }
    sendMessage(chatId, content, saved.messages, saved.pending);
  };

  const handleUpload = (file) => {
    if (!chatId) {
      createChatMutation.mutate(undefined, {
        onSuccess: ({ data }) => uploadMutation.mutate({ id: data.id, file }),
      });
      return;
    }
    uploadMutation.mutate({ id: chatId, file });
  };

  const activeStream = stream && stream.chatId === chatId ? stream : null;
  let messages = saved.messages;
  if (activeStream) {
    messages = [
      ...activeStream.history,
      {
        id: 'pending-user',
        role: 'user',
        content: activeStream.question,
        attachments: activeStream.attachments,
      },
    ];
    if (activeStream.reply.content) {
      messages.push({ id: 'pending-reply', role: 'assistant', ...activeStream.reply });
    }
  }

  const isBusy = !!stream || createChatMutation.isPending || uploadMutation.isPending;

  return (
    <div className="flex h-screen bg-slate-900">
      <Sidebar
        chats={chats}
        activeChatId={chatId}
        onNewChat={handleNewChat}
        onSelectChat={handleSelectChat}
        onDeleteChat={(id) => deleteChatMutation.mutate(id)}
        open={sidebarOpen}
        onClose={() => setSidebarOpen(false)}
      />

      <main className="flex-1 flex flex-col min-w-0">
        <header className="flex items-center gap-3 px-4 py-3 border-b border-slate-800 lg:hidden">
          <button onClick={() => setSidebarOpen(true)} className="text-slate-400 hover:text-white">
            <Bars3Icon className="w-6 h-6" />
          </button>
          <h1 className="text-sm font-medium text-slate-300 truncate">
            {chatDetail?.title || 'New Chat'}
          </h1>
        </header>

        <MessageList
          messages={messages}
          isTyping={!!activeStream && !activeStream.reply.content}
          status={activeStream?.status}
        />

        {sendError && sendError.chatId === chatId && (
          <p className="w-full max-w-4xl mx-auto px-4 pb-2 text-sm text-red-400">{sendError.message}</p>
        )}

        <ChatInput
          onSend={handleSend}
          onUpload={handleUpload}
          disabled={isBusy}
          documents={activeStream ? [] : saved.pending}
        />
      </main>
    </div>
  );
}
