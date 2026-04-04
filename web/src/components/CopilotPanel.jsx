/**
 * 中间面板：Copilot 对话 + 法条引用 + 类案检索结果
 */
import React, { useState, useRef, useEffect } from 'react';
import { Send, Loader2, BookOpen, FileSearch, ExternalLink, Clock } from 'lucide-react';
import { useStore } from '../store';

export default function CopilotPanel() {
  const { currentCase, chatHistory, loading, sendChatMessage } = useStore();
  const [input, setInput] = useState('');
  const bottomRef = useRef(null);

  // 自动滚动到最新消息
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [chatHistory.length, loading]);

  const handleSend = () => {
    if (!input.trim() || !currentCase) return;
    sendChatMessage(input.trim());
    setInput('');
  };

  return (
    <main className="flex-1 flex flex-col min-w-[360px] bg-white">
      {/* Header */}
      <header className="h-14 border-b border-slate-100 flex items-center px-6 justify-between flex-shrink-0">
        <div className="flex items-center gap-2">
          <BookOpen size={18} className="text-blue-600" />
          <h2 className="font-bold text-slate-700 text-sm">智能推理 Copilot</h2>
          {currentCase && (
            <span className="text-[10px] bg-blue-50 text-blue-600 px-2 py-0.5 rounded-full font-bold truncate max-w-[200px]">
              {currentCase.title}
            </span>
          )}
        </div>
        <span className="text-[10px] bg-slate-100 text-slate-500 px-2 py-0.5 rounded-full">V2.0</span>
      </header>

      {/* Chat area */}
      <div className="flex-1 overflow-y-auto p-6 space-y-6 bg-[#fcfcfc]">
        {!currentCase ? (
          <div className="flex flex-col items-center justify-center h-full text-slate-400">
            <FileSearch size={40} className="mb-3 text-slate-300" />
            <p className="text-sm font-medium">请从左侧选择或创建一个案件</p>
            <p className="text-xs mt-1">开始您的法律分析工作</p>
          </div>
        ) : chatHistory.length === 0 && !loading ? (
          <div className="flex flex-col items-center justify-center h-64 text-slate-400">
            <BookOpen size={32} className="mb-3 text-slate-300" />
            <p className="text-sm font-medium">输入案情问题开始分析</p>
            <p className="text-xs mt-1">可询问法律定性、风险分析、类案检索</p>
            <div className="mt-4 flex flex-wrap gap-2 justify-center">
              {['本案可能涉及什么罪名？', '有哪些关键风险点？', '需要哪些证据？'].map((q) => (
                <button
                  key={q}
                  onClick={() => { setInput(q); }}
                  className="text-[11px] px-3 py-1.5 bg-white border border-slate-200 rounded-full text-slate-600 hover:border-blue-400 hover:text-blue-600 transition-colors"
                >
                  {q}
                </button>
              ))}
            </div>
          </div>
        ) : null}

        {chatHistory.map((msg, idx) => (
          <div key={idx} className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
            <div className={`max-w-[85%] rounded-2xl p-4 text-sm shadow-sm ${
              msg.role === 'user' ? 'bg-blue-600 text-white' : 'bg-white border border-slate-100'
            }`}>
              {/* 消息正文 */}
              <div className="whitespace-pre-wrap leading-relaxed">{msg.content}</div>

              {/* 来源引用（仅 assistant） */}
              {msg.role === 'assistant' && msg.sources?.length > 0 && (
                <div className="mt-3 pt-3 border-t border-slate-100">
                  <p className="text-[10px] font-bold text-slate-400 uppercase tracking-widest mb-2">引用来源</p>
                  <div className="space-y-1.5">
                    {msg.sources.slice(0, 5).map((src, si) => (
                      <div key={si} className="flex items-start gap-1.5 text-xs text-slate-500">
                        <ExternalLink size={10} className="mt-1 flex-shrink-0 text-blue-400" />
                        <span className="leading-relaxed">
                          {src.title || src.accusation || '来源'}
                          {src.article && <span className="text-slate-400"> — {src.article}</span>}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* 相关案例 */}
              {msg.role === 'assistant' && msg.related_cases?.length > 0 && (
                <div className="mt-3 pt-3 border-t border-slate-100">
                  <p className="text-[10px] font-bold text-slate-400 uppercase tracking-widest mb-2">相似案例</p>
                  <div className="space-y-2">
                    {msg.related_cases.slice(0, 3).map((rc, ri) => (
                      <div key={ri} className="bg-slate-50 rounded-lg p-2.5 text-xs">
                        <p className="font-bold text-slate-700">{rc.accusation || '案例'}</p>
                        <p className="text-slate-500 mt-1 line-clamp-2">{rc.fact || rc.summary || ''}</p>
                        {rc.result && <p className="text-blue-600 mt-1 font-medium">判决: {rc.result}</p>}
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* 耗时 */}
              {msg.role === 'assistant' && msg.elapsed && (
                <div className="mt-2 flex items-center gap-1 text-[10px] text-slate-400">
                  <Clock size={10} /> {msg.elapsed}s
                </div>
              )}
            </div>
          </div>
        ))}

        {loading && (
          <div className="flex items-center gap-2 text-xs text-slate-400 italic">
            <Loader2 size={14} className="animate-spin text-blue-500" /> 分析计算中...
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      {/* Input */}
      <div className="p-4 border-t border-slate-100 flex-shrink-0">
        <div className="flex items-center gap-2 border border-slate-200 rounded-xl p-2 focus-within:ring-2 focus-within:ring-blue-500/20">
          <input
            className="flex-1 bg-transparent border-none outline-none text-sm p-1"
            placeholder={currentCase ? '询问法律定性、风险分析、类案检索...' : '请先选择案件'}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && handleSend()}
            disabled={!currentCase}
          />
          <button
            onClick={handleSend}
            disabled={!currentCase || !input.trim()}
            className="p-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
          >
            <Send size={16} />
          </button>
        </div>
      </div>
    </main>
  );
}
