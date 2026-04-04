/**
 * 左侧面板：案件列表 + 案情录入 + 假设管理
 */
import React, { useEffect, useState } from 'react';
import { Plus, Trash2, CheckCircle2, XCircle, HelpCircle, RefreshCw } from 'lucide-react';
import { useStore } from '../store';

export default function InputPanel() {
  const {
    cases,
    currentCase,
    hypotheses,
    loadCases,
    selectCase,
    createNewCase,
    updateCurrentCase,
    addHypothesis,
    verifyHyp,
    removeHypothesis,
  } = useStore();

  const [showNewCase, setShowNewCase] = useState(false);
  const [newTitle, setNewTitle] = useState('');
  const [newDesc, setNewDesc] = useState('');
  const [facts, setFacts] = useState('');
  const [newHyp, setNewHyp] = useState('');
  const [activeSection, setActiveSection] = useState('case'); // case | hypothesis

  useEffect(() => { loadCases(); }, [loadCases]);

  // 同步 facts 到本地
  useEffect(() => {
    if (currentCase) setFacts(currentCase.facts || '');
  }, [currentCase?.id]);

  const handleCreate = async () => {
    if (!newTitle.trim()) return;
    await createNewCase({ title: newTitle.trim(), description: newDesc.trim() });
    setNewTitle('');
    setNewDesc('');
    setShowNewCase(false);
  };

  const handleSaveFacts = async () => {
    await updateCurrentCase({ facts });
  };

  const handleAddHyp = async () => {
    if (!newHyp.trim()) return;
    await addHypothesis(newHyp.trim());
    setNewHyp('');
  };

  const statusIcon = (status) => {
    if (status === 'verified') return <CheckCircle2 size={13} className="text-green-500" />;
    if (status === 'unsupported') return <XCircle size={13} className="text-red-500" />;
    return <HelpCircle size={13} className="text-slate-400" />;
  };

  return (
    <aside className="flex flex-col h-full bg-white border-r border-slate-200">
      {/* Header */}
      <div className="p-4 border-b border-slate-100 bg-[#1a1a2e] flex items-center justify-between">
        <h1 className="text-white font-bold text-lg tracking-tight">小律宝</h1>
        <button
          onClick={() => setShowNewCase(!showNewCase)}
          className="bg-blue-600 hover:bg-blue-700 text-white p-1.5 rounded-md transition-colors"
          title="新建案件"
        >
          <Plus size={16} />
        </button>
      </div>

      {/* New case form */}
      {showNewCase && (
        <div className="p-3 border-b border-slate-100 bg-slate-50 space-y-2">
          <input
            className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg focus:ring-1 focus:ring-blue-500 outline-none"
            placeholder="案件标题"
            value={newTitle}
            onChange={(e) => setNewTitle(e.target.value)}
            autoFocus
          />
          <textarea
            className="w-full px-3 py-2 text-xs border border-slate-200 rounded-lg focus:ring-1 focus:ring-blue-500 outline-none resize-none h-16"
            placeholder="案件简述（可选）"
            value={newDesc}
            onChange={(e) => setNewDesc(e.target.value)}
          />
          <div className="flex gap-2">
            <button
              onClick={handleCreate}
              className="flex-1 text-xs font-bold bg-blue-600 text-white py-2 rounded-lg hover:bg-blue-700"
            >
              创建
            </button>
            <button
              onClick={() => setShowNewCase(false)}
              className="text-xs text-slate-500 px-3 py-2 rounded-lg hover:bg-slate-200"
            >
              取消
            </button>
          </div>
        </div>
      )}

      {/* Section tabs */}
      <div className="flex border-b border-slate-100 text-[10px] font-bold uppercase tracking-widest text-slate-400">
        <button
          onClick={() => setActiveSection('case')}
          className={`flex-1 py-2.5 ${activeSection === 'case' ? 'text-blue-600 border-b-2 border-blue-600' : ''}`}
        >
          案件信息
        </button>
        <button
          onClick={() => setActiveSection('hypothesis')}
          className={`flex-1 py-2.5 ${activeSection === 'hypothesis' ? 'text-blue-600 border-b-2 border-blue-600' : ''}`}
        >
          假设验证
        </button>
      </div>

      <div className="flex-1 overflow-y-auto">
        {/* Case List */}
        <div className="py-3 px-2">
          <h2 className="px-2 text-[10px] font-bold text-slate-400 uppercase tracking-widest mb-2">案件列表</h2>
          {cases.length === 0 && (
            <p className="px-3 py-4 text-xs text-slate-400 text-center">暂无案件，点击 + 创建</p>
          )}
          {cases.map((c) => (
            <div
              key={c.id}
              onClick={() => selectCase(c.id)}
              className={`px-3 py-2.5 rounded-lg cursor-pointer flex items-center gap-3 transition-all mb-1 ${
                currentCase?.id === c.id
                  ? 'bg-blue-50 text-blue-700 shadow-sm'
                  : 'hover:bg-slate-50 text-slate-600'
              }`}
            >
              <div className={`w-1.5 h-1.5 rounded-full ${currentCase?.id === c.id ? 'bg-blue-600' : 'bg-slate-300'}`} />
              <span className="text-xs font-bold truncate flex-1">{c.title}</span>
              <span className="text-[10px] text-slate-400">{c.created_at?.slice(0, 10)}</span>
            </div>
          ))}
        </div>

        {/* Case detail / Facts */}
        {currentCase && activeSection === 'case' && (
          <div className="p-4 border-t border-slate-100">
            <h2 className="text-[10px] font-bold text-slate-400 uppercase tracking-widest mb-3">案情描述</h2>
            <textarea
              className="w-full h-48 p-3 text-xs border border-slate-200 rounded-lg bg-slate-50 focus:ring-1 focus:ring-blue-500 outline-none resize-none leading-relaxed"
              value={facts}
              onChange={(e) => setFacts(e.target.value)}
              placeholder="请输入案情描述、补充事实、证据线索..."
            />
            <button
              onClick={handleSaveFacts}
              className="mt-2 w-full text-xs font-bold bg-slate-100 text-slate-700 py-2 rounded-lg hover:bg-slate-200"
            >
              保存案情
            </button>
          </div>
        )}

        {/* Hypotheses */}
        {currentCase && activeSection === 'hypothesis' && (
          <div className="p-4 border-t border-slate-100">
            <h2 className="text-[10px] font-bold text-slate-400 uppercase tracking-widest mb-3">假设列表</h2>

            {/* Add hypothesis */}
            <div className="flex gap-2 mb-3">
              <input
                className="flex-1 px-3 py-2 text-xs border border-slate-200 rounded-lg focus:ring-1 focus:ring-blue-500 outline-none"
                placeholder="输入假设条件，如：如果对方提交某证据..."
                value={newHyp}
                onChange={(e) => setNewHyp(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && handleAddHyp()}
              />
              <button
                onClick={handleAddHyp}
                className="p-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700"
              >
                <Plus size={14} />
              </button>
            </div>

            {/* Hypothesis list */}
            <div className="space-y-2">
              {hypotheses.map((h) => (
                <div key={h.id} className="bg-slate-50 rounded-lg p-3 border border-slate-100">
                  <div className="flex items-start gap-2">
                    {statusIcon(h.status)}
                    <span className="text-xs text-slate-700 flex-1 leading-relaxed">{h.content}</span>
                    <button
                      onClick={() => removeHypothesis(h.id)}
                      className="text-slate-400 hover:text-red-500 mt-0.5"
                    >
                      <Trash2 size={12} />
                    </button>
                  </div>
                  <div className="mt-2 flex items-center gap-2">
                    <span className={`text-[10px] px-2 py-0.5 rounded-full font-bold ${
                      h.status === 'verified' ? 'bg-green-50 text-green-600' :
                      h.status === 'unsupported' ? 'bg-red-50 text-red-600' :
                      'bg-slate-100 text-slate-500'
                    }`}>
                      {h.status === 'verified' ? '已验证' : h.status === 'unsupported' ? '已否定' : '待验证'}
                    </span>
                    {h.status === 'pending' && (
                      <button
                        onClick={() => verifyHyp(h.id)}
                        className="text-[10px] text-blue-600 font-bold hover:underline flex items-center gap-1"
                      >
                        <RefreshCw size={10} /> 验证
                      </button>
                    )}
                  </div>
                </div>
              ))}
              {hypotheses.length === 0 && (
                <p className="text-xs text-slate-400 text-center py-4">暂无假设</p>
              )}
            </div>
          </div>
        )}
      </div>
    </aside>
  );
}
