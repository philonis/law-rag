/**
 * 右侧面板：文书输出 + 时间线
 * 支持查看、编辑、生成、导出
 */
import React, { useState } from 'react';
import { FileText, Download, RefreshCw, Edit3, Save, X, Loader2, Plus } from 'lucide-react';
import { useStore } from '../store';
import { getDocumentExportUrl } from '../api';

const TABS = [
  { key: 'accusation', label: '证据需求' },
  { key: 'defense', label: '风险评估' },
  { key: 'verdict', label: '风险提示' },
];

function formatTimelineDate(value) {
  if (!value) return '未标注';
  return value.length >= 10 ? value.slice(0, 10) : value;
}

export default function OutputPanel() {
  const {
    currentCase,
    timeline,
    documents,
    loading,
    generateDocs,
    updateDoc,
    addTimelineEntry,
    removeTimelineEntry,
  } = useStore();
  const [activeTab, setActiveTab] = useState('accusation');
  const [editingId, setEditingId] = useState(null);
  const [editContent, setEditContent] = useState('');
  const [timelineInput, setTimelineInput] = useState('');

  const currentDoc = documents.find((d) => d.type === activeTab);

  const handleStartEdit = (doc) => {
    setEditingId(doc.id);
    setEditContent(doc.content);
  };

  const handleSave = async () => {
    if (!editingId) return;
    await updateDoc(editingId, { content: editContent });
    setEditingId(null);
  };

  const handleCancel = () => {
    setEditingId(null);
    setEditContent('');
  };

  const handleGenerate = () => {
    generateDocs(activeTab);
  };

  const handleAddTimeline = async () => {
    if (!timelineInput.trim()) return;
    await addTimelineEntry(timelineInput);
    setTimelineInput('');
  };

  return (
    <section className="flex flex-col h-full bg-slate-50 border-l border-slate-200">
      <div className="p-4 flex justify-between items-center bg-white border-b border-slate-200">
        <div className="flex items-center gap-2 font-bold text-sm text-slate-700">
          <FileText size={18} className="text-blue-600" /> 标准文书
        </div>
        <button
          onClick={handleGenerate}
          disabled={!currentCase || loading}
          className="text-[11px] bg-blue-600 text-white px-3 py-1.5 rounded-lg font-bold hover:bg-blue-700 disabled:opacity-40 transition-colors flex items-center gap-1"
        >
          {loading ? <Loader2 size={12} className="animate-spin" /> : <RefreshCw size={12} />}
          {currentDoc ? '重新生成' : '生成文书'}
        </button>
      </div>

      <div className="flex bg-white text-[11px] font-bold uppercase tracking-wider text-slate-400 border-b border-slate-200">
        {TABS.map((tab) => (
          <button
            key={tab.key}
            onClick={() => { setActiveTab(tab.key); setEditingId(null); }}
            className={`flex-1 py-3 transition-colors ${
              activeTab === tab.key ? 'text-blue-600 border-b-2 border-blue-600' : 'hover:text-slate-600'
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      <div className="flex-1 p-4 overflow-y-auto space-y-4">
        {!currentCase ? (
          <div className="flex flex-col items-center justify-center h-full text-slate-400">
            <FileText size={40} className="mb-3 text-slate-300" />
            <p className="text-sm">选择案件后生成文书</p>
          </div>
        ) : !currentDoc ? (
          <div className="flex flex-col items-center justify-center h-64 text-slate-400 bg-white rounded-xl border border-slate-200">
            <FileText size={32} className="mb-3 text-slate-300" />
            <p className="text-sm">尚未生成{TABS.find((tab) => tab.key === activeTab)?.label}</p>
            <button
              onClick={handleGenerate}
              disabled={loading}
              className="mt-3 text-xs font-bold bg-blue-600 text-white px-4 py-2 rounded-lg hover:bg-blue-700 disabled:opacity-40"
            >
              {loading ? '生成中...' : '立即生成'}
            </button>
          </div>
        ) : (
          <div className="bg-white rounded-xl border border-slate-200 shadow-sm">
            <div className="p-4 border-b border-slate-100 flex items-center justify-between">
              <div>
                <h3 className="text-sm font-bold text-slate-800">{currentDoc.title}</h3>
                <p className="text-[10px] text-slate-400 mt-1">
                  生成于 {currentDoc.generated_at?.slice(0, 16)?.replace('T', ' ')}
                </p>
              </div>
              <div className="flex gap-1.5">
                {editingId === currentDoc.id ? (
                  <>
                    <button onClick={handleSave} className="p-1.5 text-green-600 hover:bg-green-50 rounded-md" title="保存">
                      <Save size={14} />
                    </button>
                    <button onClick={handleCancel} className="p-1.5 text-slate-400 hover:bg-slate-100 rounded-md" title="取消">
                      <X size={14} />
                    </button>
                  </>
                ) : (
                  <>
                    <button
                      onClick={() => handleStartEdit(currentDoc)}
                      className="p-1.5 text-slate-500 hover:bg-slate-100 rounded-md"
                      title="编辑"
                    >
                      <Edit3 size={14} />
                    </button>
                    <a
                      href={getDocumentExportUrl(currentDoc.id)}
                      className="p-1.5 text-slate-500 hover:bg-slate-100 rounded-md"
                      title="导出 Word"
                    >
                      <Download size={14} />
                    </a>
                  </>
                )}
              </div>
            </div>

            <div className="p-5">
              {editingId === currentDoc.id ? (
                <textarea
                  className="w-full min-h-[320px] p-3 text-sm border border-slate-200 rounded-lg focus:ring-1 focus:ring-blue-500 outline-none resize-y leading-relaxed font-mono"
                  value={editContent}
                  onChange={(e) => setEditContent(e.target.value)}
                  autoFocus
                />
              ) : (
                <div className="text-sm text-slate-700 leading-relaxed whitespace-pre-wrap">
                  {currentDoc.content}
                </div>
              )}
            </div>
          </div>
        )}

        {currentCase && (
          <div className="bg-white rounded-xl border border-slate-200 shadow-sm">
            <div className="p-4 border-b border-slate-100">
              <h3 className="text-[11px] font-bold text-slate-400 uppercase tracking-widest">案件时间线</h3>
            </div>
            <div className="p-4 space-y-3">
              <div className="flex gap-2">
                <input
                  className="flex-1 px-3 py-2 text-xs border border-slate-200 rounded-lg focus:ring-1 focus:ring-blue-500 outline-none"
                  placeholder="添加事件，例如：2026-04-03 收到对方起诉状"
                  value={timelineInput}
                  onChange={(e) => setTimelineInput(e.target.value)}
                  onKeyDown={(e) => e.key === 'Enter' && handleAddTimeline()}
                />
                <button
                  onClick={handleAddTimeline}
                  disabled={!timelineInput.trim()}
                  className="px-3 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:opacity-40"
                  title="添加时间线"
                >
                  <Plus size={14} />
                </button>
              </div>

              {timeline.length === 0 ? (
                <p className="text-xs text-slate-400 py-2">暂无时间线</p>
              ) : (
                <div className="space-y-2">
                  {timeline.map((item) => (
                    <div key={item.id} className="flex items-start gap-3 rounded-lg border border-slate-100 bg-slate-50 p-3">
                      <div className="w-20 flex-shrink-0 text-[10px] font-bold text-slate-400">
                        {formatTimelineDate(item.date)}
                      </div>
                      <div className="flex-1 text-xs leading-relaxed text-slate-700">{item.content}</div>
                      <button
                        onClick={() => removeTimelineEntry(item.id)}
                        className="text-[10px] text-slate-400 hover:text-red-500"
                      >
                        删除
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}
      </div>
    </section>
  );
}
