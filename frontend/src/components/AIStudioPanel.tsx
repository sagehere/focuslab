import { useCallback, useEffect, useState } from 'react';
import { api } from '../api';
import type {
  AIAnalysisExerciseRecommendation,
  AIBrakeScenarioPayload,
  AIConnectionTestResult,
  AIGeneratedExercise,
  AIGenerationBatch,
  AIMathSwitchPayload,
  AIModuleTemplate,
  AIPromptPreview,
  AIProviderPreset,
  AIReadingPayload,
  AIRecitationPayload,
  AIServiceConfig,
  ChildProfile,
  ModuleType,
  ReadingSegment,
} from '../types';

interface AIStudioPanelProps {
  profile: ChildProfile;
  parentPin: string;
  prefill?: AIAnalysisExerciseRecommendation | null;
  onPrefillConsumed?: () => void;
}

const MODULE_SHORT_LABELS: Record<ModuleType, string> = {
  reading: '审题舱',
  recitation: '记忆舱',
  math_switch: '稳算舱',
  brake: '刹车舱',
};

const BATCH_STATUS_META: Record<string, { label: string; cls: string }> = {
  draft: { label: '待审核', cls: 'tag-amber' },
  partially_published: { label: '部分发布', cls: 'tag-amber' },
  published: { label: '已发布', cls: 'tag-success' },
  archived: { label: '已归档', cls: 'tag-neutral' },
  failed: { label: '生成失败', cls: 'tag-amber' },
};

function segmentsToBracketText(segments: ReadingSegment[]): string {
  return segments.map((s) => (s.is_trap ? `[[${s.text}]]` : s.text)).join('');
}

function bracketTextToSegments(template: string): ReadingSegment[] {
  const parts = template.split(/(\[\[.*?\]\])/g).filter(Boolean);
  return parts.map((p) => {
    if (p.startsWith('[[') && p.endsWith(']]')) {
      return { text: p.slice(2, -2), is_trap: true };
    }
    return { text: p, is_trap: false };
  });
}

export function AIStudioPanel({
  profile,
  parentPin,
  prefill,
  onPrefillConsumed,
}: AIStudioPanelProps) {
  const ageGroup: 'junior' | 'senior' = profile.age <= 10 ? 'junior' : 'senior';

  // Config state
  const [config, setConfig] = useState<AIServiceConfig | null>(null);
  const [showConfig, setShowConfig] = useState(false);
  const [cfgEnabled, setCfgEnabled] = useState(true);
  const [cfgProviderName, setCfgProviderName] = useState('OpenAI 兼容服务');
  const [cfgBaseUrl, setCfgBaseUrl] = useState('https://api.openai.com/v1');
  const [cfgApiKey, setCfgApiKey] = useState('');
  const [cfgModel, setCfgModel] = useState('gpt-4o-mini');
  const [cfgTemp, setCfgTemp] = useState(0.7);
  const [cfgTimeout, setCfgTimeout] = useState(60);
  const [cfgMaxTokens, setCfgMaxTokens] = useState(2800);
  const [savingCfg, setSavingCfg] = useState(false);
  const [testingCfg, setTestingCfg] = useState(false);
  const [cfgFeedback, setCfgFeedback] = useState<{ ok: boolean; text: string } | null>(null);
  const [testResult, setTestResult] = useState<AIConnectionTestResult | null>(null);

  // Templates & generation form state
  const [templates, setTemplates] = useState<AIModuleTemplate[]>([]);
  const [module, setModule] = useState<ModuleType>('reading');
  const [subject, setSubject] = useState('数学');
  const [topic, setTopic] = useState('');
  const [difficulty, setDifficulty] = useState(profile.age <= 10 ? 2 : 3);
  const [count, setCount] = useState(3);
  const [userInstruction, setUserInstruction] = useState('');
  const [useDiagnostic, setUseDiagnostic] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [genError, setGenError] = useState<string | null>(null);

  // Prompt preview state
  const [promptPreview, setPromptPreview] = useState<AIPromptPreview | null>(null);
  const [loadingPreview, setLoadingPreview] = useState(false);

  // Batches & review state
  const [batches, setBatches] = useState<AIGenerationBatch[]>([]);
  const [selectedBatchId, setSelectedBatchId] = useState<number | null>(null);
  const [checkedIds, setCheckedIds] = useState<Set<number>>(new Set());
  const [publishing, setPublishing] = useState(false);
  const [actionNotice, setActionNotice] = useState<{ ok: boolean; text: string } | null>(null);

  // Inline editing state
  const [editingItemId, setEditingItemId] = useState<number | null>(null);
  const [editTitle, setEditTitle] = useState('');
  const [editReadingTemplate, setEditReadingTemplate] = useState('');
  const [editReadingOptions, setEditReadingOptions] = useState('');
  const [editReadingCorrect, setEditReadingCorrect] = useState(0);
  const [editReadingExplanation, setEditReadingExplanation] = useState('');
  const [editRecContent, setEditRecContent] = useState('');
  const [editRecTip, setEditRecTip] = useState('');
  const [editJsonFallback, setEditJsonFallback] = useState('');
  const [savingEdit, setSavingEdit] = useState(false);

  const loadAll = useCallback(async () => {
    const [cfg, tpls, batchList] = await Promise.all([
      api.getAIConfig(parentPin),
      api.listAITemplates(parentPin),
      api.listAIBatches(parentPin, profile.id),
    ]);
    setConfig(cfg);
    setCfgEnabled(cfg.enabled);
    setCfgProviderName(cfg.provider_name);
    setCfgBaseUrl(cfg.base_url);
    setCfgModel(cfg.model);
    setCfgTemp(cfg.temperature);
    setCfgTimeout(cfg.timeout_seconds);
    setCfgMaxTokens(cfg.max_tokens);
    if (!cfg.is_ready) {
      setShowConfig(true);
    }
    setTemplates(tpls);
    setBatches(batchList);
    if (batchList.length > 0) {
      setSelectedBatchId((prev) => prev ?? batchList[0].id);
    }
  }, [parentPin, profile.id]);

  useEffect(() => {
    loadAll().catch((err) => {
      setGenError(err instanceof Error ? err.message : '加载 AI 服务配置失败');
    });
  }, [loadAll]);

  useEffect(() => {
    if (!prefill) return;
    setModule(prefill.module);
    setSubject(prefill.subject);
    setTopic(prefill.topic);
    setDifficulty(prefill.difficulty);
    setCount(prefill.count);
    setUserInstruction(prefill.user_instruction || prefill.rationale);
    setUseDiagnostic(true);
    setPromptPreview(null);
    setActionNotice({
      ok: true,
      text: `已根据 AI 成绩诊断自动填好「${MODULE_SHORT_LABELS[prefill.module]} · ${prefill.topic}」出题参数，可直接点击生成草稿！`,
    });
    onPrefillConsumed?.();
  }, [prefill, onPrefillConsumed]);

  const activeTemplate = templates.find((t) => t.module === module) || null;
  const activeBatch = batches.find((b) => b.id === selectedBatchId) || batches[0] || null;

  useEffect(() => {
    if (!activeBatch) {
      setCheckedIds(new Set());
      return;
    }
    setCheckedIds(new Set(activeBatch.items.filter((i) => i.status === 'draft').map((i) => i.id)));
    setEditingItemId(null);
  }, [activeBatch?.id]);

  const handleSelectModule = (mod: ModuleType) => {
    setModule(mod);
    setPromptPreview(null);
    const tpl = templates.find((t) => t.module === mod);
    if (tpl) {
      setSubject(tpl.default_subject);
      setCount(tpl.default_count);
    }
    setTopic('');
  };

  const applyPreset = (preset: AIProviderPreset) => {
    setCfgProviderName(preset.name);
    setCfgBaseUrl(preset.base_url);
    setCfgModel(preset.default_model);
    setCfgEnabled(true);
    setTestResult(null);
    setCfgFeedback({ ok: true, text: `已填入「${preset.name}」模板，请填写 API Key 后保存并测试连通。` });
  };

  const handleSaveConfig = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavingCfg(true);
    setCfgFeedback(null);
    try {
      const updated = await api.updateAIConfig(parentPin, {
        enabled: cfgEnabled,
        provider_name: cfgProviderName,
        base_url: cfgBaseUrl,
        api_key: cfgApiKey.trim() ? cfgApiKey.trim() : undefined,
        model: cfgModel,
        temperature: cfgTemp,
        timeout_seconds: cfgTimeout,
        max_tokens: cfgMaxTokens,
      });
      setConfig(updated);
      setCfgApiKey('');
      setCfgFeedback({
        ok: true,
        text: updated.is_ready
          ? 'AI 服务配置已保存并就绪，可以开始生成定制练习！'
          : '配置已保存，但服务尚未完全就绪（请确认已勾选启用并填写 API Key）。',
      });
    } catch (err) {
      setCfgFeedback({ ok: false, text: err instanceof Error ? err.message : '保存失败' });
    } finally {
      setSavingCfg(false);
    }
  };

  const handleTestConnection = async () => {
    setTestingCfg(true);
    setTestResult(null);
    try {
      const res = await api.testAIConfig(parentPin, {
        base_url: cfgBaseUrl,
        api_key: cfgApiKey.trim() ? cfgApiKey.trim() : undefined,
        model: cfgModel,
        timeout_seconds: Math.min(30, cfgTimeout),
      });
      setTestResult(res);
    } catch (err) {
      setTestResult({
        ok: false,
        latency_ms: 0,
        model_used: cfgModel,
        endpoint: cfgBaseUrl,
        message: err instanceof Error ? err.message : '连通测试失败',
      });
    } finally {
      setTestingCfg(false);
    }
  };

  const handlePreviewPrompt = async () => {
    if (promptPreview) {
      setPromptPreview(null);
      return;
    }
    setLoadingPreview(true);
    setGenError(null);
    try {
      const preview = await api.previewAIPrompt(parentPin, {
        profile_id: profile.id,
        module,
        age_group: ageGroup,
        subject,
        topic,
        difficulty,
        count,
        user_instruction: userInstruction,
        use_diagnostic_context: useDiagnostic,
      });
      setPromptPreview(preview);
    } catch (err) {
      setGenError(err instanceof Error ? err.message : '无法预览提示词');
    } finally {
      setLoadingPreview(false);
    }
  };

  const handleGenerate = async (e: React.FormEvent) => {
    e.preventDefault();
    setGenerating(true);
    setGenError(null);
    setActionNotice(null);
    try {
      const created = await api.generateAIExercises(parentPin, {
        profile_id: profile.id,
        module,
        age_group: ageGroup,
        subject,
        topic,
        difficulty,
        count,
        user_instruction: userInstruction,
        use_diagnostic_context: useDiagnostic,
        auto_publish: false,
      });
      setBatches((prev) => [created, ...prev]);
      setSelectedBatchId(created.id);
      setCheckedIds(new Set(created.items.filter((i) => i.status === 'draft').map((i) => i.id)));
      setActionNotice({
        ok: true,
        text: `已生成 ${created.generated_count} 项「${MODULE_SHORT_LABELS[created.module]}」草稿并完成自动校验！请预览审核后一键发布至孩子端。`,
      });
    } catch (err) {
      setGenError(err instanceof Error ? err.message : 'AI 生成练习失败');
    } finally {
      setGenerating(false);
    }
  };

  const toggleCheck = (id: number) => {
    setCheckedIds((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const handlePublishSelected = async () => {
    if (!activeBatch || checkedIds.size === 0) return;
    setPublishing(true);
    setActionNotice(null);
    try {
      const res = await api.publishAIBatch(parentPin, activeBatch.id, Array.from(checkedIds));
      setBatches((prev) => prev.map((b) => (b.id === res.batch.id ? res.batch : b)));
      setCheckedIds(new Set(res.batch.items.filter((i) => i.status === 'draft').map((i) => i.id)));
      setActionNotice({ ok: true, text: res.target_summary });
    } catch (err) {
      setActionNotice({ ok: false, text: err instanceof Error ? err.message : '发布失败' });
    } finally {
      setPublishing(false);
    }
  };

  const handleSetItemStatus = async (item: AIGeneratedExercise, nextStatus: 'draft' | 'rejected') => {
    try {
      const updated = await api.setAIExerciseStatus(parentPin, item.id, nextStatus);
      setBatches((prev) =>
        prev.map((b) =>
          b.id === updated.batch_id
            ? {
                ...b,
                items: b.items.map((it) => (it.id === updated.id ? updated : it)),
              }
            : b,
        ),
      );
      setCheckedIds((prev) => {
        const next = new Set(prev);
        if (nextStatus === 'draft') next.add(updated.id);
        else next.delete(updated.id);
        return next;
      });
    } catch (err) {
      setActionNotice({ ok: false, text: err instanceof Error ? err.message : '更新状态失败' });
    }
  };

  const handleDeleteItem = async (item: AIGeneratedExercise) => {
    try {
      await api.deleteAIExercise(parentPin, item.id);
      setBatches((prev) =>
        prev.map((b) =>
          b.id === item.batch_id
            ? { ...b, items: b.items.filter((it) => it.id !== item.id) }
            : b,
        ),
      );
      setCheckedIds((prev) => {
        const next = new Set(prev);
        next.delete(item.id);
        return next;
      });
      setActionNotice({ ok: true, text: `已删除练习「${item.title}」（若已发布，孩子端题库也已同步移除）。` });
    } catch (err) {
      setActionNotice({ ok: false, text: err instanceof Error ? err.message : '删除失败' });
    }
  };

  const beginEditItem = (item: AIGeneratedExercise) => {
    setEditingItemId(item.id);
    setEditTitle(item.title);
    if (item.module === 'reading') {
      const p = item.payload as unknown as AIReadingPayload;
      setEditReadingTemplate(segmentsToBracketText(p.segments || []));
      setEditReadingOptions((p.options || []).join('\n'));
      setEditReadingCorrect(p.correct_option_index ?? 0);
      setEditReadingExplanation(p.explanation || '');
    } else if (item.module === 'recitation') {
      const p = item.payload as unknown as AIRecitationPayload;
      setEditRecContent(p.content || '');
      setEditRecTip(p.memory_tip || '');
    } else {
      setEditJsonFallback(JSON.stringify(item.payload, null, 2));
    }
  };

  const saveEditItem = async (item: AIGeneratedExercise) => {
    setSavingEdit(true);
    setActionNotice(null);
    try {
      let nextPayload: Record<string, unknown> = { ...item.payload };
      if (item.module === 'reading') {
        const opts = editReadingOptions
          .split('\n')
          .map((s) => s.trim())
          .filter(Boolean);
        nextPayload = {
          ...item.payload,
          segments: bracketTextToSegments(editReadingTemplate),
          options: opts,
          correct_option_index: editReadingCorrect,
          explanation: editReadingExplanation,
        };
      } else if (item.module === 'recitation') {
        nextPayload = {
          ...item.payload,
          title: editTitle,
          content: editRecContent,
          memory_tip: editRecTip,
        };
      } else {
        nextPayload = JSON.parse(editJsonFallback);
      }

      const updated = await api.updateAIExercise(parentPin, item.id, {
        title: editTitle,
        payload: nextPayload,
      });
      setBatches((prev) =>
        prev.map((b) =>
          b.id === updated.batch_id
            ? { ...b, items: b.items.map((it) => (it.id === updated.id ? updated : it)) }
            : b,
        ),
      );
      setEditingItemId(null);
      setActionNotice({ ok: true, text: '修改已保存并通过自动校验。' });
    } catch (err) {
      setActionNotice({ ok: false, text: err instanceof Error ? err.message : '保存修改失败' });
    } finally {
      setSavingEdit(false);
    }
  };

  const renderExercisePreviewBody = (item: AIGeneratedExercise) => {
    if (item.module === 'reading') {
      const p = item.payload as unknown as AIReadingPayload;
      return (
        <div style={{ display: 'grid', gap: '0.6rem' }}>
          <div className="ai-stem-preview">
            {(p.segments || []).map((seg, idx) => (
              <span key={idx} className={seg.is_trap ? 'seg-marked' : undefined} style={{ padding: seg.is_trap ? '0.05rem 0.28rem' : undefined, borderRadius: '6px' }}>
                {seg.text}
              </span>
            ))}
          </div>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: '0.4rem' }}>
            {(p.options || []).map((opt, idx) => (
              <div
                key={idx}
                className="panel-subtle"
                style={{
                  padding: '0.45rem 0.7rem',
                  fontSize: '0.86rem',
                  border: idx === p.correct_option_index ? '1.5px solid var(--success)' : '1px solid var(--border)',
                  background: idx === p.correct_option_index ? 'var(--success-soft)' : undefined,
                }}
              >
                <strong>{String.fromCharCode(65 + idx)}.</strong> {opt}
                {idx === p.correct_option_index && <span className="tag tag-success" style={{ marginLeft: '0.4rem' }}>正解</span>}
              </div>
            ))}
          </div>
          <div className="muted" style={{ fontSize: '0.84rem' }}>
            <strong>陷阱类型：</strong>{p.trap_type} · <strong>慢读锁定：</strong>{p.lock_seconds}s · <strong>解析：</strong>{p.explanation}
          </div>
        </div>
      );
    }

    if (item.module === 'recitation') {
      const p = item.payload as unknown as AIRecitationPayload;
      return (
        <div style={{ display: 'grid', gap: '0.55rem' }}>
          <div className="panel-subtle" style={{ whiteSpace: 'pre-wrap', fontSize: '0.96rem', lineHeight: 1.8 }}>
            {p.content}
          </div>
          {p.memory_tip && (
            <div style={{ fontSize: '0.85rem' }}>
              <strong>记忆窍门：</strong>
              <span className="muted">{p.memory_tip}</span>
            </div>
          )}
          {p.key_points?.length > 0 && (
            <div className="quick-chip-row" style={{ marginTop: 0 }}>
              {p.key_points.map((kp, i) => (
                <span key={i} className="tag tag-neutral">{kp}</span>
              ))}
            </div>
          )}
        </div>
      );
    }

    if (item.module === 'math_switch') {
      const p = item.payload as unknown as AIMathSwitchPayload;
      const opClass = p.op === '+' ? 'op-add' : p.op === '-' ? 'op-sub' : 'op-mul';
      return (
        <div style={{ display: 'grid', gap: '0.55rem' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.85rem', flexWrap: 'wrap' }}>
            <div className="mono" style={{ fontSize: '1.25rem', fontWeight: 700, display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
              <span>{p.a}</span>
              <span className={`op-badge ${opClass}`} style={{ padding: '0.1rem 0.5rem', fontSize: '1rem' }}>
                {p.op}
              </span>
              <span>{p.b} = {p.answer}</span>
            </div>
            <div style={{ display: 'flex', gap: '0.35rem', flexWrap: 'wrap' }}>
              {(p.choices || []).map((c, idx) => (
                <span
                  key={idx}
                  className={`tag mono ${c === p.answer ? 'tag-success' : 'tag-neutral'}`}
                >
                  {c}
                </span>
              ))}
            </div>
          </div>
          <div className="muted" style={{ fontSize: '0.84rem' }}>
            <strong>防粗心点：</strong>{p.trap_type} · <strong>提示：</strong>{p.hint}
          </div>
        </div>
      );
    }

    const p = item.payload as unknown as AIBrakeScenarioPayload;
    return (
      <div style={{ display: 'grid', gap: '0.55rem' }}>
        <div style={{ fontSize: '0.9rem' }}>
          <strong>规则说明：</strong>{p.rule_summary}
        </div>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '0.6rem' }}>
          <div className="panel-subtle" style={{ padding: '0.65rem 0.85rem' }}>
            <div style={{ fontSize: '0.8rem', fontWeight: 700, color: 'var(--success)', marginBottom: '0.35rem' }}>
              放行信号（{p.go_label}）
            </div>
            <div className="quick-chip-row" style={{ marginTop: 0 }}>
              {(p.go_cues || []).map((c, i) => (
                <span key={i} className="tag tag-success">{c}</span>
              ))}
            </div>
          </div>
          <div className="panel-subtle" style={{ padding: '0.65rem 0.85rem' }}>
            <div style={{ fontSize: '0.8rem', fontWeight: 700, color: 'var(--stop)', marginBottom: '0.35rem' }}>
              刹停信号（{p.stop_label}）
            </div>
            <div className="quick-chip-row" style={{ marginTop: 0 }}>
              {(p.stop_cues || []).map((c, i) => (
                <span key={i} className="tag tag-amber">{c}</span>
              ))}
            </div>
          </div>
        </div>
        <div className="muted mono" style={{ fontSize: '0.8rem' }}>
          红灯比例 {Math.round((p.stop_ratio || 0.32) * 100)}% · SSD {p.ssd_ms}ms · 窗口 {p.response_window_ms}ms · {p.coaching_tip}
        </div>
      </div>
    );
  };

  return (
    <div style={{ display: 'grid', gap: '1.25rem' }}>
      {/* Step 1: OpenAI-Compatible AI Service Configuration */}
      <div className="panel">
        <div className="arena-header" style={{ marginBottom: showConfig ? '1rem' : 0 }}>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
              <span className="tag">AI 练习工坊 · OpenAI 兼容服务</span>
              {config?.is_ready ? (
                <span className="tag tag-success">
                  已就绪 · {config.provider_name} ({config.model})
                </span>
              ) : (
                <span className="tag tag-amber">待配置接口密钥</span>
              )}
            </div>
            <h2 style={{ marginTop: '0.35rem', marginBottom: '0.2rem' }}>
              智能靶向生成「{profile.name}」专属练习
            </h2>
            <p className="muted" style={{ margin: 0, fontSize: '0.86rem' }}>
              流程：配置 OpenAI 兼容服务 → 选择训练舱与知识点 → AI 生成并自动验算校验 → 家长审核微调 → 一键发布至孩子端
            </p>
          </div>
          <button
            id="btn-ai-toggle-config"
            type="button"
            className="btn"
            onClick={() => setShowConfig((s) => !s)}
          >
            {showConfig ? '收起服务配置' : '配置 AI 接口'}
          </button>
        </div>

        {showConfig && (
          <form onSubmit={handleSaveConfig} className="panel-subtle" style={{ display: 'grid', gap: '0.9rem' }}>
            {config && config.presets.length > 0 && (
              <div>
                <div style={{ fontSize: '0.82rem', fontWeight: 600, marginBottom: '0.35rem' }}>
                  常用 OpenAI 兼容服务快捷填充：
                </div>
                <div className="quick-chip-row" style={{ marginTop: 0 }}>
                  {config.presets.map((preset) => (
                    <button
                      key={preset.key}
                      type="button"
                      className="quick-chip"
                      onClick={() => applyPreset(preset)}
                      title={preset.note}
                    >
                      {preset.name}
                    </button>
                  ))}
                </div>
              </div>
            )}

            <div className="editor-fields-grid">
              <label className="field-label">
                服务名称
                <input
                  className="input"
                  value={cfgProviderName}
                  onChange={(e) => setCfgProviderName(e.target.value)}
                  placeholder="如：DeepSeek / OpenAI / 通义千问"
                  required
                />
              </label>
              <label className="field-label">
                Base URL（兼容 /v1/chat/completions）
                <input
                  id="input-ai-base-url"
                  className="input mono"
                  value={cfgBaseUrl}
                  onChange={(e) => setCfgBaseUrl(e.target.value)}
                  placeholder="https://api.openai.com/v1"
                  required
                />
              </label>
              <label className="field-label">
                模型名称 (Model)
                <input
                  id="input-ai-model"
                  className="input mono"
                  value={cfgModel}
                  onChange={(e) => setCfgModel(e.target.value)}
                  placeholder="gpt-4o-mini / deepseek-chat / qwen-plus"
                  required
                />
              </label>
            </div>

            <div className="editor-fields-grid">
              <label className="field-label">
                API Key {config?.has_api_key ? `（已保存：${config.api_key_masked}，留空保持不变）` : '（本地 Ollama 可留空）'}
                <input
                  id="input-ai-api-key"
                  type="password"
                  className="input mono"
                  value={cfgApiKey}
                  onChange={(e) => setCfgApiKey(e.target.value)}
                  placeholder={config?.has_api_key ? '留空沿用已保存密钥，或粘贴新密钥覆盖' : 'sk-...'}
                />
              </label>
              <label className="field-label">
                创造度 Temperature ({cfgTemp})
                <input
                  type="number"
                  min={0}
                  max={1.5}
                  step={0.1}
                  className="input mono"
                  value={cfgTemp}
                  onChange={(e) => setCfgTemp(Number(e.target.value))}
                />
              </label>
              <label className="field-label">
                超时（秒）/ 最大输出 Token
                <div style={{ display: 'flex', gap: '0.45rem' }}>
                  <input
                    type="number"
                    min={10}
                    max={180}
                    className="input mono"
                    value={cfgTimeout}
                    onChange={(e) => setCfgTimeout(Number(e.target.value))}
                  />
                  <input
                    type="number"
                    min={256}
                    max={8192}
                    step={256}
                    className="input mono"
                    value={cfgMaxTokens}
                    onChange={(e) => setCfgMaxTokens(Number(e.target.value))}
                  />
                </div>
              </label>
            </div>

            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.75rem' }}>
              <label style={{ display: 'flex', alignItems: 'center', gap: '0.45rem', fontSize: '0.88rem', cursor: 'pointer' }}>
                <input
                  type="checkbox"
                  checked={cfgEnabled}
                  onChange={(e) => setCfgEnabled(e.target.checked)}
                />
                启用 AI 练习生成服务
              </label>
              <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
                <button
                  id="btn-ai-test"
                  type="button"
                  className="btn"
                  disabled={testingCfg}
                  onClick={handleTestConnection}
                >
                  {testingCfg ? '连通测试中...' : '测试接口连通'}
                </button>
                <button id="btn-ai-save-config" type="submit" className="btn btn-primary" disabled={savingCfg}>
                  {savingCfg ? '保存中...' : '保存配置'}
                </button>
              </div>
            </div>

            {cfgFeedback && (
              <div className={`feedback-banner ${cfgFeedback.ok ? 'feedback-ok' : 'feedback-hint'}`}>
                {cfgFeedback.text}
              </div>
            )}
            {testResult && (
              <div className={`feedback-banner ${testResult.ok ? 'feedback-ok' : 'feedback-hint'}`}>
                {testResult.message}
              </div>
            )}
          </form>
        )}
      </div>

      {/* Step 2: Exercise Generation Form */}
      <form onSubmit={handleGenerate} className="panel" style={{ display: 'grid', gap: '1rem' }}>
        <div>
          <h3 style={{ marginBottom: '0.2rem' }}>1. 选择目标训练舱与出题规格</h3>
          <p className="muted" style={{ margin: 0, fontSize: '0.85rem' }}>
            不同训练舱使用独立的结构化提示词、JSON 数据契约与后端科学/算术自动校验规则。
          </p>
        </div>

        <div className="preset-grid" style={{ marginTop: 0 }}>
          {templates.map((tpl) => (
            <button
              key={tpl.module}
              type="button"
              className={`preset-card ${module === tpl.module ? 'selected' : ''}`}
              onClick={() => handleSelectModule(tpl.module)}
            >
              <div>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.4rem' }}>
                  <strong>{tpl.label}</strong>
                </div>
                <p className="muted" style={{ fontSize: '0.8rem', margin: '0.35rem 0 0' }}>
                  {tpl.cognitive_target}
                </p>
              </div>
              <span className="muted" style={{ fontSize: '0.76rem' }}>
                {tpl.publish_target}
              </span>
            </button>
          ))}
        </div>

        <div className="editor-fields-grid">
          <label className="field-label">
            适用年龄段（跟随当前档案）
            <input
              className="input"
              value={ageGroup === 'junior' ? `7–10岁 探索者 (${profile.age}岁)` : `11–16岁 实验室 (${profile.age}岁)`}
              disabled
            />
          </label>
          <label className="field-label">
            学科 / 领域
            <select className="select" value={subject} onChange={(e) => setSubject(e.target.value)}>
              {(activeTemplate?.suggested_subjects || ['数学', '语文', '英语']).map((s) => (
                <option key={s} value={s}>
                  {s}
                </option>
              ))}
            </select>
          </label>
          <label className="field-label">
            难度档位 (80% 胜任区)
            <select
              className="select"
              value={difficulty}
              onChange={(e) => setDifficulty(Number(e.target.value))}
            >
              <option value={1}>Lv.1 基础热身</option>
              <option value={2}>Lv.2 稳步巩固</option>
              <option value={3}>Lv.3 进阶辨析</option>
              <option value={4}>Lv.4 综合挑战</option>
              <option value={5}>Lv.5 高阶思维</option>
            </select>
          </label>
          <label className="field-label">
            生成数量 (1–{activeTemplate?.max_count ?? 8})
            <input
              type="number"
              min={1}
              max={activeTemplate?.max_count ?? 8}
              className="input mono"
              value={count}
              onChange={(e) => setCount(Number(e.target.value))}
            />
          </label>
        </div>

        <label className="field-label">
          知识点 / 主题方向（留空则由 AI 结合易错规律精选）
          <input
            id="input-ai-topic"
            className="input"
            value={topic}
            onChange={(e) => setTopic(e.target.value)}
            placeholder="例如：长度单位换算、杜甫写景唐诗、100以内退位减法变号..."
          />
          {activeTemplate && (
            <div className="quick-chip-row">
              {(activeTemplate.example_topics[ageGroup] || []).map((ex) => (
                <button
                  key={ex}
                  type="button"
                  className="quick-chip"
                  onClick={() => setTopic(ex)}
                >
                  + {ex}
                </button>
              ))}
            </div>
          )}
        </label>

        <label className="field-label">
          家长补充要求 / 粘贴近期作业错题或课文重点（可选）
          <textarea
            id="input-ai-instruction"
            className="textarea"
            style={{ minHeight: '76px' }}
            value={userInstruction}
            onChange={(e) => setUserInstruction(e.target.value)}
            placeholder="例如：孩子最近总是把“至少”看漏，或者直接粘贴一道原错题，让 AI 照着举一反三出 3 道变式题..."
          />
        </label>

        {activeTemplate && (
          <div className="panel-subtle" style={{ fontSize: '0.82rem', display: 'grid', gap: '0.25rem' }}>
            <strong>后台自动校验护栏：</strong>
            <div className="muted">{activeTemplate.validation_rules.join(' · ')}</div>
          </div>
        )}

        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.75rem' }}>
          <label style={{ display: 'flex', alignItems: 'center', gap: '0.45rem', fontSize: '0.86rem', cursor: 'pointer' }}>
            <input
              type="checkbox"
              checked={useDiagnostic}
              onChange={(e) => setUseDiagnostic(e.target.checked)}
            />
            自动注入「{profile.name}」近期正确率、冲动率与已存在题库去重上下文
          </label>

          <div style={{ display: 'flex', gap: '0.55rem', flexWrap: 'wrap' }}>
            <button
              id="btn-ai-preview-prompt"
              type="button"
              className="btn"
              disabled={loadingPreview}
              onClick={handlePreviewPrompt}
            >
              {loadingPreview ? '组装中...' : promptPreview ? '隐藏提示词预览' : '预览提示词与契约'}
            </button>
            <button
              id="btn-ai-generate"
              type="submit"
              className="btn btn-primary"
              disabled={generating || !config?.is_ready}
            >
              {generating ? 'AI 出题并校验中...' : `生成 ${count} 项练习草稿`}
            </button>
          </div>
        </div>

        {genError && <div className="feedback-banner feedback-hint">{genError}</div>}

        {promptPreview && (
          <div className="panel-subtle" style={{ display: 'grid', gap: '0.75rem' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.4rem' }}>
              <strong>提示词预览（版本 {promptPreview.prompt_version}）</strong>
              <span className="tag tag-neutral">
                {MODULE_SHORT_LABELS[promptPreview.module]} · {promptPreview.age_group}
              </span>
            </div>
            <div>
              <div className="muted" style={{ fontSize: '0.78rem', marginBottom: '0.25rem' }}>System Prompt</div>
              <pre className="ai-code-block">{promptPreview.system_prompt}</pre>
            </div>
            <div>
              <div className="muted" style={{ fontSize: '0.78rem', marginBottom: '0.25rem' }}>User Prompt（含学习者诊断上下文）</div>
              <pre className="ai-code-block">{promptPreview.user_prompt}</pre>
            </div>
          </div>
        )}
      </form>

      {/* Step 3: Review, Edit, and Publish Workbench */}
      <div className="panel" style={{ display: 'grid', gap: '1rem' }}>
        <div className="arena-header" style={{ marginBottom: 0 }}>
          <div>
            <h3 style={{ marginBottom: '0.2rem' }}>2. 审核草稿与发布至孩子端</h3>
            <p className="muted" style={{ margin: 0, fontSize: '0.85rem' }}>
              所有 AI 生成练习先进入「草稿审核台」，家长可逐题检查、微调、剔除后一键同步到对应训练舱。
            </p>
          </div>
          {activeBatch && checkedIds.size > 0 && (
            <button
              id="btn-ai-publish-selected"
              type="button"
              className="btn btn-primary"
              disabled={publishing}
              onClick={handlePublishSelected}
            >
              {publishing ? '发布中...' : `发布所选 ${checkedIds.size} 项至孩子端`}
            </button>
          )}
        </div>

        {actionNotice && (
          <div className={`feedback-banner ${actionNotice.ok ? 'feedback-ok' : 'feedback-hint'}`}>
            {actionNotice.text}
          </div>
        )}

        {batches.length === 0 ? (
          <div className="panel-subtle" style={{ textAlign: 'center', padding: '1.8rem' }}>
            <p className="muted" style={{ margin: 0 }}>
              还没有 AI 生成记录。配置好接口后，在上方选择训练舱点击「生成练习草稿」即可开始！
            </p>
          </div>
        ) : (
          <>
            <div style={{ display: 'flex', gap: '0.45rem', flexWrap: 'wrap' }}>
              {batches.map((b) => {
                const st = BATCH_STATUS_META[b.status] || { label: b.status, cls: 'tag-neutral' };
                return (
                  <button
                    key={b.id}
                    type="button"
                    className={`btn btn-sm ${activeBatch?.id === b.id ? 'btn-primary' : ''}`}
                    onClick={() => setSelectedBatchId(b.id)}
                  >
                    #{b.id} {MODULE_SHORT_LABELS[b.module]}
                    {b.topic ? ` · ${b.topic.slice(0, 10)}` : ''}
                    <span className={`tag ${st.cls}`} style={{ marginLeft: '0.3rem' }}>
                      {st.label}
                    </span>
                  </button>
                );
              })}
            </div>

            {activeBatch && (
              <div style={{ display: 'grid', gap: '0.85rem' }}>
                <div className="panel-subtle" style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: '0.5rem', fontSize: '0.84rem' }}>
                  <div>
                    <strong>批次 #{activeBatch.id}</strong> · {MODULE_SHORT_LABELS[activeBatch.module]} ·{' '}
                    {activeBatch.subject} · Lv.{activeBatch.difficulty}
                    {activeBatch.provider_model && <span className="muted"> · 模型 {activeBatch.provider_model}</span>}
                  </div>
                  <div className="mono muted">
                    生成 {activeBatch.generated_count} 项
                    {activeBatch.latency_ms ? ` · ${activeBatch.latency_ms}ms` : ''}
                    {activeBatch.prompt_tokens != null
                      ? ` · Token ${activeBatch.prompt_tokens}+${activeBatch.completion_tokens ?? 0}`
                      : ''}
                  </div>
                </div>

                {activeBatch.error_message && (
                  <div className="feedback-banner feedback-hint">{activeBatch.error_message}</div>
                )}

                {activeBatch.items.map((item) => {
                  const isDraft = item.status === 'draft';
                  const isPublished = item.status === 'published';
                  const isRejected = item.status === 'rejected';
                  const isEditing = editingItemId === item.id;

                  return (
                    <div
                      key={item.id}
                      className={`editor-step-card ${isRejected ? 'disabled-step' : ''}`}
                    >
                      <div className="editor-step-head">
                        <div style={{ display: 'flex', alignItems: 'center', gap: '0.55rem', flexWrap: 'wrap' }}>
                          {isDraft && (
                            <input
                              type="checkbox"
                              checked={checkedIds.has(item.id)}
                              onChange={() => toggleCheck(item.id)}
                              aria-label={`勾选发布 ${item.title}`}
                            />
                          )}
                          <strong>{item.title}</strong>
                          <span className="tag tag-neutral">Lv.{item.difficulty}</span>
                          {isPublished && <span className="tag tag-success">已发布至孩子端</span>}
                          {isDraft && <span className="tag tag-amber">待审核草稿</span>}
                          {isRejected && <span className="tag tag-neutral">已剔除</span>}
                        </div>

                        <div style={{ display: 'flex', gap: '0.35rem', flexWrap: 'wrap' }}>
                          <button
                            type="button"
                            className="btn btn-sm btn-ghost"
                            onClick={() => (isEditing ? setEditingItemId(null) : beginEditItem(item))}
                          >
                            {isEditing ? '取消编辑' : '编辑微调'}
                          </button>
                          {isDraft && (
                            <button
                              type="button"
                              className="btn btn-sm btn-ghost"
                              onClick={() => handleSetItemStatus(item, 'rejected')}
                            >
                              剔除
                            </button>
                          )}
                          {isRejected && (
                            <button
                              type="button"
                              className="btn btn-sm btn-ghost"
                              onClick={() => handleSetItemStatus(item, 'draft')}
                            >
                              恢复草稿
                            </button>
                          )}
                          <button
                            type="button"
                            className="btn btn-sm btn-ghost"
                            onClick={() => handleDeleteItem(item)}
                          >
                            删除
                          </button>
                        </div>
                      </div>

                      {isEditing ? (
                        <div style={{ display: 'grid', gap: '0.65rem' }}>
                          <label className="field-label">
                            标题
                            <input
                              className="input"
                              value={editTitle}
                              onChange={(e) => setEditTitle(e.target.value)}
                            />
                          </label>
                          {item.module === 'reading' ? (
                            <>
                              <label className="field-label">
                                题干（用 [[陷阱词]] 标记）
                                <input
                                  className="input"
                                  value={editReadingTemplate}
                                  onChange={(e) => setEditReadingTemplate(e.target.value)}
                                />
                              </label>
                              <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr', gap: '0.65rem' }}>
                                <label className="field-label">
                                  选项（每行一个）
                                  <textarea
                                    className="textarea"
                                    style={{ minHeight: '90px' }}
                                    value={editReadingOptions}
                                    onChange={(e) => setEditReadingOptions(e.target.value)}
                                  />
                                </label>
                                <div style={{ display: 'grid', gap: '0.5rem', alignContent: 'start' }}>
                                  <label className="field-label">
                                    正确选项索引 (0=A)
                                    <input
                                      type="number"
                                      min={0}
                                      max={5}
                                      className="input mono"
                                      value={editReadingCorrect}
                                      onChange={(e) => setEditReadingCorrect(Number(e.target.value))}
                                    />
                                  </label>
                                  <label className="field-label">
                                    错因解析
                                    <input
                                      className="input"
                                      value={editReadingExplanation}
                                      onChange={(e) => setEditReadingExplanation(e.target.value)}
                                    />
                                  </label>
                                </div>
                              </div>
                            </>
                          ) : item.module === 'recitation' ? (
                            <>
                              <label className="field-label">
                                背诵正文（换行分隔句段）
                                <textarea
                                  className="textarea"
                                  style={{ minHeight: '100px' }}
                                  value={editRecContent}
                                  onChange={(e) => setEditRecContent(e.target.value)}
                                />
                              </label>
                              <label className="field-label">
                                记忆窍门
                                <input
                                  className="input"
                                  value={editRecTip}
                                  onChange={(e) => setEditRecTip(e.target.value)}
                                />
                              </label>
                            </>
                          ) : (
                            <label className="field-label">
                              结构化 JSON（保存时将自动重新验算/校验安全区间）
                              <textarea
                                className="textarea mono"
                                style={{ minHeight: '140px', fontSize: '0.82rem' }}
                                value={editJsonFallback}
                                onChange={(e) => setEditJsonFallback(e.target.value)}
                              />
                            </label>
                          )}
                          <div style={{ display: 'flex', gap: '0.5rem' }}>
                            <button
                              type="button"
                              className="btn btn-primary btn-sm"
                              disabled={savingEdit}
                              onClick={() => saveEditItem(item)}
                            >
                              {savingEdit ? '校验保存中...' : '保存并重新校验'}
                            </button>
                            <button
                              type="button"
                              className="btn btn-sm"
                              onClick={() => setEditingItemId(null)}
                            >
                              取消
                            </button>
                          </div>
                        </div>
                      ) : (
                        renderExercisePreviewBody(item)
                      )}

                      {item.validation_notes.length > 0 && (
                        <div style={{ display: 'flex', gap: '0.4rem', flexWrap: 'wrap' }}>
                          {item.validation_notes.map((note, idx) => (
                            <span key={idx} className="tag tag-success" style={{ fontSize: '0.75rem' }}>
                              ✓ {note}
                            </span>
                          ))}
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
}
