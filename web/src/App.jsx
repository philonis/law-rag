import React, { useState, useEffect, useRef, useCallback } from 'react';
import { 
  Plus, 
  MessageSquare, 
  FileText, 
  Clock, 
  CheckCircle2, 
  XCircle, 
  HelpCircle, 
  ExternalLink, 
  ChevronRight, 
  Edit3, 
  Download, 
  Copy, 
  Send,
  Loader2,
  Search,
  AlertTriangle,
  FileSearch,
  GripVertical
} from 'lucide-react';

// --- 常量配置 ---
const COLORS = {
  primary: '#1a1a2e',    // 深藏蓝
  bg: '#f8f9fa',         // 浅灰白
  card: '#ffffff',       // 纯白
  accent: '#2563eb',     // 正蓝
  secondary: '#64748b',  // 灰蓝
  success: '#16a34a',    // 绿
  warning: '#ea580c',    // 橙
  error: '#dc2626',      // 红
};

const App = () => {
  // --- 布局状态 (拖拽相关) ---
  const [leftWidth, setLeftWidth] = useState(280); // 初始像素宽度
  const [rightWidth, setRightWidth] = useState(400); // 初始像素宽度
  const isResizingLeft = useRef(false);
  const isResizingRight = useRef(false);

  // --- 业务状态 ---
  const [currentCase, setCurrentCase] = useState('张某盗窃案');
  const [activeTab, setActiveTab] = useState('evidence'); 
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [isGenerating, setIsGenerating] = useState(false);
  const [inputValue, setInputValue] = useState('');
  const [showCitationPopup, setShowCitationPopup] = useState(null);
  const [caseList, setCaseList] = useState([
    { id: 1, name: '张某盗窃案', date: '2024-03-24' },
    { id: 2, name: '李某合同纠纷', date: '2024-03-20' },
    { id: 3, name: '某科技公司侵权案', date: '2024-03-15' },
  ]);

  const [hypotheses, setHypotheses] = useState([
    { id: 1, text: '如有监控录像', status: 'pending' },
    { id: 2, text: '对方有前科', status: 'supported' },
    { id: 3, text: '无法人证', status: 'unsupported' },
  ]);

  const [chatHistory, setChatHistory] = useState([
    { role: 'assistant', content: '您好，我是小律宝。请描述案情，我可以为您进行法律定性分析、匹配相似案例并生成标准法律文书。' }
  ]);

  // --- 拖拽逻辑 ---
  const startResizingLeft = useCallback((e) => {
    isResizingLeft.current = true;
    document.body.style.cursor = 'col-resize';
    document.body.style.userSelect = 'none';
  }, []);

  const startResizingRight = useCallback((e) => {
    isResizingRight.current = true;
    document.body.style.cursor = 'col-resize';
    document.body.style.userSelect = 'none';
  }, []);

  const stopResizing = useCallback(() => {
    isResizingLeft.current = false;
    isResizingRight.current = false;
    document.body.style.cursor = 'default';
    document.body.style.userSelect = 'auto';
  }, []);

  const resize = useCallback((e) => {
    if (isResizingLeft.current) {
      const newWidth = e.clientX;
      if (newWidth > 150 && newWidth < 450) {
        setLeftWidth(newWidth);
      }
    } else if (isResizingRight.current) {
      const newWidth = window.innerWidth - e.clientX;
      if (newWidth > 250 && newWidth < 600) {
        setRightWidth(newWidth);
      }
    }
  }, []);

  useEffect(() => {
    window.addEventListener('mousemove', resize);
    window.addEventListener('mouseup', stopResizing);
    return () => {
      window.removeEventListener('mousemove', resize);
      window.removeEventListener('mouseup', stopResizing);
    };
  }, [resize, stopResizing]);

  // --- 模拟操作 ---
  const handleSendMessage = () => {
    if (!inputValue.trim()) return;
    const newUserMsg = { role: 'user', content: inputValue };
    setChatHistory([...chatHistory, newUserMsg]);
    setInputValue('');
    setIsAnalyzing(true);
    setTimeout(() => {
      const assistantMsg = { 
        role: 'assistant', 
        content: `根据您描述的情况，这可能涉及 **盗窃罪**。\n\n**法律定性：** 秘密窃取他人财物，数额较大。\n**置信度：** 高 [引用: CAIL-2023-082]`,
        isAnalysis: true
      };
      setChatHistory(prev => [...prev, assistantMsg]);
      setIsAnalyzing(false);
    }, 1500);
  };

  const handleGenerateAll = () => {
    setIsGenerating(true);
    setTimeout(() => setIsGenerating(false), 2000);
  };

  return (
    <div className="flex h-screen w-screen overflow-hidden text-slate-800 font-sans" style={{ backgroundColor: COLORS.bg }}>
      
      {/* --- 左侧面板 --- */}
      <aside 
        style={{ width: `${leftWidth}px` }} 
        className="flex-shrink-0 flex flex-col bg-white border-r border-slate-200"
      >
        <div className="p-4 border-b border-slate-100 flex justify-between items-center bg-[#1a1a2e]">
          <h1 className="text-white font-bold text-lg tracking-tight">小律宝</h1>
          <button className="bg-blue-600 hover:bg-blue-700 text-white p-1 rounded-md">
            <Plus size={16} />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto">
          <section className="py-4 px-2">
            <h2 className="px-2 text-[10px] font-bold text-slate-400 uppercase tracking-widest mb-2">案件列表</h2>
            {caseList.map(item => (
              <div 
                key={item.id}
                onClick={() => setCurrentCase(item.name)}
                className={`px-3 py-2.5 rounded-lg cursor-pointer flex items-center gap-3 transition-all mb-1 ${currentCase === item.name ? 'bg-blue-50 text-blue-700 shadow-sm' : 'hover:bg-slate-50 text-slate-600'}`}
              >
                <div className={`w-1.5 h-1.5 rounded-full ${currentCase === item.name ? 'bg-blue-600' : 'bg-slate-300'}`}></div>
                <span className="text-xs font-bold truncate">{item.name}</span>
              </div>
            ))}
          </section>
          <div className="p-4">
            <h2 className="text-[10px] font-bold text-slate-400 uppercase tracking-widest mb-3">案情录入</h2>
            <textarea 
              className="w-full h-40 p-3 text-xs border border-slate-200 rounded-lg bg-slate-50 focus:ring-1 focus:ring-blue-500 outline-none resize-none"
              defaultValue="对方趁我不注意拿走了我的手机..."
            />
          </div>
        </div>
      </aside>

      {/* 左侧拖拽条 */}
      <div 
        onMouseDown={startResizingLeft}
        className="w-1 hover:w-1.5 transition-all bg-transparent hover:bg-blue-400 cursor-col-resize z-50 flex items-center justify-center group"
      >
        <div className="h-8 w-1 bg-slate-200 rounded group-hover:bg-blue-500"></div>
      </div>

      {/* --- 中间面板 (自适应) --- */}
      <main className="flex-1 flex flex-col min-w-[400px] bg-white">
        <header className="h-14 border-b border-slate-100 flex items-center px-6 justify-between bg-white">
          <div className="flex items-center gap-2">
            <MessageSquare size={18} className="text-blue-600" />
            <h2 className="font-bold text-slate-700 text-sm">智能推理 Copilot</h2>
          </div>
          <span className="text-[10px] bg-slate-100 text-slate-500 px-2 py-0.5 rounded-full">V1.0</span>
        </header>

        <div className="flex-1 overflow-y-auto p-6 space-y-6 bg-[#fcfcfc]">
          {chatHistory.map((msg, idx) => (
            <div key={idx} className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
              <div className={`max-w-[85%] rounded-2xl p-4 text-sm shadow-sm ${
                msg.role === 'user' ? 'bg-blue-600 text-white' : 'bg-white border border-slate-100'
              }`}>
                {msg.content}
              </div>
            </div>
          ))}
          {isAnalyzing && (
            <div className="flex items-center gap-2 text-xs text-slate-400 italic">
              <Loader2 size={14} className="animate-spin text-blue-500" /> 分析计算中...
            </div>
          )}
        </div>

        <div className="p-4 border-t border-slate-100">
          <div className="flex items-center gap-2 border border-slate-200 rounded-xl p-2 focus-within:ring-2 focus-within:ring-blue-500/20">
            <input 
              className="flex-1 bg-transparent border-none outline-none text-sm p-1"
              placeholder="继续询问法律细节..."
              value={inputValue}
              onChange={(e) => setInputValue(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && handleSendMessage()}
            />
            <button onClick={handleSendMessage} className="p-2 bg-blue-600 text-white rounded-lg"><Send size={16} /></button>
          </div>
        </div>
      </main>

      {/* 右侧拖拽条 */}
      <div 
        onMouseDown={startResizingRight}
        className="w-1 hover:w-1.5 transition-all bg-transparent hover:bg-blue-400 cursor-col-resize z-50 flex items-center justify-center group"
      >
        <div className="h-8 w-1 bg-slate-200 rounded group-hover:bg-blue-500"></div>
      </div>

      {/* --- 右侧面板 --- */}
      <section 
        style={{ width: `${rightWidth}px` }} 
        className="flex-shrink-0 bg-slate-50 flex flex-col border-l border-slate-200"
      >
        <div className="p-4 flex justify-between items-center bg-white border-b border-slate-200">
          <div className="flex items-center gap-2 font-bold text-sm text-slate-700">
            <FileText size={18} className="text-blue-600" /> 标准文书
          </div>
          <button 
            onClick={handleGenerateAll}
            className="text-[11px] bg-blue-600 text-white px-3 py-1.5 rounded-lg font-bold"
          >
            {isGenerating ? '生成中...' : '重新生成'}
          </button>
        </div>

        <div className="flex bg-white text-[11px] font-bold uppercase tracking-wider text-slate-400 border-b border-slate-200">
          <button onClick={() => setActiveTab('evidence')} className={`flex-1 py-3 ${activeTab === 'evidence' ? 'text-blue-600 border-b-2 border-blue-600' : ''}`}>证据需求</button>
          <button onClick={() => setActiveTab('risk')} className={`flex-1 py-3 ${activeTab === 'risk' ? 'text-blue-600 border-b-2 border-blue-600' : ''}`}>风险评估</button>
        </div>

        <div className="flex-1 p-6 overflow-y-auto">
          <div className="bg-white rounded-xl border border-slate-200 p-6 min-h-[400px] shadow-sm">
            <h3 className="text-xs font-bold text-blue-600 mb-4 tracking-widest">PROMPT OUTPUT</h3>
            <div className="space-y-4">
              <div className="h-2 w-3/4 bg-slate-100 rounded"></div>
              <div className="h-2 w-full bg-slate-100 rounded"></div>
              <div className="h-2 w-5/6 bg-slate-100 rounded"></div>
              <div className="pt-4 border-t border-slate-50 space-y-2">
                {[1, 2, 3].map(i => (
                  <div key={i} className="flex gap-2 items-center">
                    <div className="w-1.5 h-1.5 bg-blue-400 rounded-full"></div>
                    <div className="h-2 flex-1 bg-slate-50 rounded"></div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
};

export default App;
