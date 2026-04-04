/**
 * 小律宝 — 律师工作台主界面
 * 三栏布局：左侧案件输入 | 中间 Copilot 推理 | 右侧文书输出
 */
import React, { useState, useCallback, useEffect, useRef } from 'react';
import { StoreProvider } from './store';
import InputPanel from './components/InputPanel';
import CopilotPanel from './components/CopilotPanel';
import OutputPanel from './components/OutputPanel';

function Workbench() {
  const [leftWidth, setLeftWidth] = useState(280);
  const [rightWidth, setRightWidth] = useState(400);
  const resizingRef = useRef(null); // 'left' | 'right' | null

  const onMouseDown = useCallback((side) => (e) => {
    e.preventDefault();
    resizingRef.current = side;
    document.body.style.cursor = 'col-resize';
    document.body.style.userSelect = 'none';
  }, []);

  const onMouseMove = useCallback((e) => {
    if (!resizingRef.current) return;
    if (resizingRef.current === 'left') {
      const w = e.clientX;
      if (w >= 200 && w <= 450) setLeftWidth(w);
    } else {
      const w = window.innerWidth - e.clientX;
      if (w >= 280 && w <= 600) setRightWidth(w);
    }
  }, []);

  const onMouseUp = useCallback(() => {
    resizingRef.current = null;
    document.body.style.cursor = 'default';
    document.body.style.userSelect = 'auto';
  }, []);

  useEffect(() => {
    window.addEventListener('mousemove', onMouseMove);
    window.addEventListener('mouseup', onMouseUp);
    return () => {
      window.removeEventListener('mousemove', onMouseMove);
      window.removeEventListener('mouseup', onMouseUp);
    };
  }, [onMouseMove, onMouseUp]);

  return (
    <div className="flex h-screen w-screen overflow-hidden text-slate-800 font-sans bg-[#f8f9fa]">
      {/* 左侧 */}
      <div style={{ width: `${leftWidth}px` }} className="flex-shrink-0 overflow-hidden">
        <InputPanel />
      </div>

      {/* 拖拽条 */}
      <div
        onMouseDown={onMouseDown('left')}
        className="w-1 hover:w-1.5 bg-transparent hover:bg-blue-400 cursor-col-resize z-50 flex items-center justify-center group flex-shrink-0 transition-all"
      >
        <div className="h-8 w-1 bg-slate-200 rounded group-hover:bg-blue-500" />
      </div>

      {/* 中间 */}
      <CopilotPanel />

      {/* 拖拽条 */}
      <div
        onMouseDown={onMouseDown('right')}
        className="w-1 hover:w-1.5 bg-transparent hover:bg-blue-400 cursor-col-resize z-50 flex items-center justify-center group flex-shrink-0 transition-all"
      >
        <div className="h-8 w-1 bg-slate-200 rounded group-hover:bg-blue-500" />
      </div>

      {/* 右侧 */}
      <div style={{ width: `${rightWidth}px` }} className="flex-shrink-0 overflow-hidden">
        <OutputPanel />
      </div>
    </div>
  );
}

export default function App() {
  return (
    <StoreProvider>
      <Workbench />
    </StoreProvider>
  );
}
