/**
 * 轻量状态管理 — 用 React Context + useReducer 集中案件状态。
 * 不引第三方状态库，保持依赖最小。
 */
import React, { createContext, useContext, useReducer, useCallback } from 'react';
import * as api from './api';

/* ─── State ─── */
const initialState = {
  cases: [],            // 案件列表
  currentCase: null,    // 当前打开的案件 {id, title, description, facts, tags}
  chatHistory: [],      // 中间面板对话 [{role, content, sources, related_cases}]
  hypotheses: [],       // 当前案件假设列表
  timeline: [],         // 当前案件时间线
  documents: [],        // 当前案件文书列表
  loading: false,       // 全局加载标记
  error: null,          // 错误信息
};

/* ─── Actions ─── */
const ACTION = {
  SET_CASES: 'SET_CASES',
  SET_CURRENT_CASE: 'SET_CURRENT_CASE',
  UPDATE_CURRENT_CASE: 'UPDATE_CURRENT_CASE',
  ADD_CHAT: 'ADD_CHAT',
  CLEAR_CHAT: 'CLEAR_CHAT',
  SET_HYPOTHESES: 'SET_HYPOTHESES',
  SET_TIMELINE: 'SET_TIMELINE',
  SET_DOCUMENTS: 'SET_DOCUMENTS',
  SET_LOADING: 'SET_LOADING',
  SET_ERROR: 'SET_ERROR',
};

function reducer(state, action) {
  switch (action.type) {
    case ACTION.SET_CASES:
      return { ...state, cases: action.payload };
    case ACTION.SET_CURRENT_CASE:
      return {
        ...state,
        currentCase: action.payload,
        chatHistory: [],
        hypotheses: [],
        timeline: [],
        documents: [],
      };
    case ACTION.UPDATE_CURRENT_CASE:
      return { ...state, currentCase: { ...state.currentCase, ...action.payload } };
    case ACTION.ADD_CHAT:
      return { ...state, chatHistory: [...state.chatHistory, action.payload] };
    case ACTION.CLEAR_CHAT:
      return { ...state, chatHistory: [] };
    case ACTION.SET_HYPOTHESES:
      return { ...state, hypotheses: action.payload };
    case ACTION.SET_TIMELINE:
      return { ...state, timeline: action.payload };
    case ACTION.SET_DOCUMENTS:
      return { ...state, documents: action.payload };
    case ACTION.SET_LOADING:
      return { ...state, loading: action.payload };
    case ACTION.SET_ERROR:
      return { ...state, error: action.payload };
    default:
      return state;
  }
}

/* ─── Context ─── */
const StoreContext = createContext(null);

export function StoreProvider({ children }) {
  const [state, dispatch] = useReducer(reducer, initialState);

  /* ── Cases ── */
  const loadCases = useCallback(async () => {
    try {
      const cases = await api.listCases();
      dispatch({ type: ACTION.SET_CASES, payload: cases });
    } catch (e) {
      dispatch({ type: ACTION.SET_ERROR, payload: e.message });
    }
  }, []);

  const selectCase = useCallback(async (caseId) => {
    dispatch({ type: ACTION.SET_LOADING, payload: true });
    dispatch({ type: ACTION.SET_ERROR, payload: null });
    try {
      const [caseData, hyps, timeline, docs] = await Promise.all([
        api.getCase(caseId),
        api.listHypotheses(caseId).catch(() => []),
        api.listTimeline(caseId).catch(() => []),
        api.getCaseDocuments(caseId).catch(() => ({ documents: [] })),
      ]);
      dispatch({ type: ACTION.SET_CURRENT_CASE, payload: caseData });
      dispatch({ type: ACTION.SET_HYPOTHESES, payload: hyps });
      dispatch({ type: ACTION.SET_TIMELINE, payload: timeline });
      dispatch({ type: ACTION.SET_DOCUMENTS, payload: docs.documents || [] });
    } catch (e) {
      dispatch({ type: ACTION.SET_ERROR, payload: e.message });
    } finally {
      dispatch({ type: ACTION.SET_LOADING, payload: false });
    }
  }, []);

  const createNewCase = useCallback(async (data) => {
    const newCase = await api.createCase(data);
    dispatch({ type: ACTION.SET_CASES, payload: [newCase, ...state.cases] });
    dispatch({ type: ACTION.SET_CURRENT_CASE, payload: newCase });
    return newCase;
  }, [state.cases]);

  const updateCurrentCase = useCallback(async (updates) => {
    if (!state.currentCase) return;
    const updated = await api.updateCase(state.currentCase.id, updates);
    dispatch({ type: ACTION.UPDATE_CURRENT_CASE, payload: updated });
    dispatch({
      type: ACTION.SET_CASES,
      payload: state.cases.map((c) => (c.id === updated.id ? updated : c)),
    });
  }, [state.currentCase, state.cases]);

  /* ── Chat ── */
  const sendChatMessage = useCallback(async (question) => {
    if (!state.currentCase) return;
    dispatch({ type: ACTION.ADD_CHAT, payload: { role: 'user', content: question } });
    dispatch({ type: ACTION.SET_LOADING, payload: true });
    dispatch({ type: ACTION.SET_ERROR, payload: null });
    try {
      const result = await api.sendCaseChat(state.currentCase.id, {
        question,
        user_type: 'lawyer',
      });
      dispatch({
        type: ACTION.ADD_CHAT,
        payload: {
          role: 'assistant',
          content: result.answer,
          sources: result.sources || [],
          related_cases: result.related_cases || [],
          elapsed: result.elapsed_seconds,
        },
      });
    } catch (e) {
      dispatch({ type: ACTION.ADD_CHAT, payload: { role: 'assistant', content: `错误: ${e.message}` } });
    } finally {
      dispatch({ type: ACTION.SET_LOADING, payload: false });
    }
  }, [state.currentCase]);

  /* ── Hypotheses ── */
  const addHypothesis = useCallback(async (content) => {
    if (!state.currentCase) return;
    const hyp = await api.createHypothesis(state.currentCase.id, { content });
    dispatch({ type: ACTION.SET_HYPOTHESES, payload: [hyp, ...state.hypotheses] });
  }, [state.currentCase, state.hypotheses]);

  const verifyHyp = useCallback(async (hypId) => {
    const result = await api.verifyHypothesis(hypId);
    dispatch({
      type: ACTION.SET_HYPOTHESES,
      payload: state.hypotheses.map((h) =>
        h.id === hypId ? { ...h, status: result.status, verification_result: result.verification_result } : h
      ),
    });
    if (result.answer) {
      dispatch({
        type: ACTION.ADD_CHAT,
        payload: {
          role: 'assistant',
          content: result.answer,
          sources: [
            ...(result.verification_result?.retrieved_laws || []),
            ...(result.verification_result?.similar_cases || []),
          ],
        },
      });
    }
  }, [state.hypotheses]);

  const removeHypothesis = useCallback(async (hypId) => {
    await api.deleteHypothesis(hypId);
    dispatch({ type: ACTION.SET_HYPOTHESES, payload: state.hypotheses.filter((h) => h.id !== hypId) });
  }, [state.hypotheses]);

  /* ── Timeline ── */
  const addTimelineEntry = useCallback(async (content, date) => {
    if (!state.currentCase || !content?.trim()) return;
    const entry = await api.createTimelineEntry(state.currentCase.id, {
      content: content.trim(),
      date,
    });
    dispatch({
      type: ACTION.SET_TIMELINE,
      payload: [...state.timeline, entry].sort((a, b) => `${a.date}${a.created_at}`.localeCompare(`${b.date}${b.created_at}`)),
    });
  }, [state.currentCase, state.timeline]);

  const removeTimelineEntry = useCallback(async (entryId) => {
    await api.deleteTimelineEntry(entryId);
    dispatch({ type: ACTION.SET_TIMELINE, payload: state.timeline.filter((item) => item.id !== entryId) });
  }, [state.timeline]);

  /* ── Documents ── */
  const generateDocs = useCallback(async (docType = 'all') => {
    if (!state.currentCase) return;
    dispatch({ type: ACTION.SET_LOADING, payload: true });
    dispatch({ type: ACTION.SET_ERROR, payload: null });
    try {
      const result = await api.generateDocuments(state.currentCase.id, docType);
      const generated = result.documents || [];
      const merged = [...state.documents.filter((doc) => !generated.some((item) => item.type === doc.type)), ...generated];
      dispatch({ type: ACTION.SET_DOCUMENTS, payload: merged });
    } catch (e) {
      dispatch({ type: ACTION.SET_ERROR, payload: e.message });
    } finally {
      dispatch({ type: ACTION.SET_LOADING, payload: false });
    }
  }, [state.currentCase, state.documents]);

  const updateDoc = useCallback(async (docId, updates) => {
    const updated = await api.updateDocument(docId, updates);
    dispatch({
      type: ACTION.SET_DOCUMENTS,
      payload: state.documents.map((d) => (d.id === docId ? { ...d, ...updated } : d)),
    });
  }, [state.documents]);

  /* ── Helpers ── */
  const clearError = useCallback(() => dispatch({ type: ACTION.SET_ERROR, payload: null }), []);

  const value = {
    ...state,
    loadCases,
    selectCase,
    createNewCase,
    updateCurrentCase,
    sendChatMessage,
    addHypothesis,
    verifyHyp,
    removeHypothesis,
    addTimelineEntry,
    removeTimelineEntry,
    generateDocs,
    updateDoc,
    clearError,
  };

  return <StoreContext.Provider value={value}>{children}</StoreContext.Provider>;
}

export function useStore() {
  const ctx = useContext(StoreContext);
  if (!ctx) throw new Error('useStore must be used within <StoreProvider>');
  return ctx;
}
