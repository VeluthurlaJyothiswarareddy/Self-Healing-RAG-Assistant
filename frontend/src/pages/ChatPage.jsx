import { useCallback, useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Bars3Icon } from '@heroicons/react/24/outline';
import { useAuth } from '../contexts/AuthContext';
import { chatApi, documentsApi } from '../services/api';
import Sidebar from '../components/Sidebar';
import MessageList from '../components/MessageList';
import ChatInput from '../components/ChatInput';

export default function ChatPage() {
  const { user } = useAuth();
  const { chatId } = useParams();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [localMessages, setLocalMessages] = useState([]);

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
      return data;
    },
    enabled: !!chatId,
  });

  useEffect(() => {
    if (chatDetail?.messages) {
      setLocalMessages(chatDetail.messages);
    }
  }, [chatDetail]);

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

  const sendMutation = useMutation({
    mutationFn: (content) =>
      chatApi.sendMessage(chatId, { user_id: user.id, content }),
    onMutate: async (content) => {
      const tempUser = {
        id: `temp-${Date.now()}`,
        role: 'user',
        content,
        sources: [],
        confidence: null,
      };
      setLocalMessages((prev) => [...prev, tempUser]);
    },
    onSuccess: ({ data }) => {
      const assistantMsg = {
        id: `assistant-${Date.now()}`,
        role: 'assistant',
        content: data.answer,
        sources: data.sources,
        confidence: data.confidence,
      };
      setLocalMessages((prev) => [...prev, assistantMsg]);
      queryClient.invalidateQueries({ queryKey: ['chat', chatId] });
      queryClient.invalidateQueries({ queryKey: ['chats'] });
    },
    onError: () => {
      setLocalMessages((prev) => prev.slice(0, -1));
    },
  });

  const uploadMutation = useMutation({
    mutationFn: (file) => chatApi.upload(chatId, user.id, file),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['documents', chatId] });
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

  const handleSend = (content) => {
    if (!chatId) {
      createChatMutation.mutate(undefined, {
        onSuccess: ({ data }) => {
          navigate(`/chat/${data.id}`);
          setTimeout(() => {
            chatApi.sendMessage(data.id, { user_id: user.id, content }).then(() => {
              queryClient.invalidateQueries({ queryKey: ['chat', data.id] });
              queryClient.invalidateQueries({ queryKey: ['chats'] });
            });
          }, 300);
        },
      });
      return;
    }
    sendMutation.mutate(content);
  };

  const isBusy = sendMutation.isPending || createChatMutation.isPending || uploadMutation.isPending;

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

        <MessageList messages={localMessages} isTyping={sendMutation.isPending} />

        <ChatInput
          onSend={handleSend}
          onUpload={(file) => chatId && uploadMutation.mutate(file)}
          disabled={isBusy}
          documents={documents}
        />
      </main>
    </div>
  );
}
