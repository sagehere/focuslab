import { useEffect, useMemo, useState } from 'react';
import { api } from '../api';
import type { ChildProfile, RecitationItem } from '../types';
import { sound } from '../utils/sound';

interface RecitationModuleProps {
  profile: ChildProfile;
  onExit: () => void;
  onProfileUpdated: () => void;
}

const STAGE_NAMES = ['L0 全文通读', 'L1 挖空 30%', 'L2 挖空 65%', 'L3 首字提示'];

interface TokenPart {
  text: string;
  masked: boolean;
  key: string;
}

function tokenizeForStage(content: string, stage: number): TokenPart[] {
  const isEnglish = /[a-zA-Z]{4,}/.test(content);
  const rawTokens = isEnglish
    ? content.split(/(\s+|[.,!?;:\n]+)/)
    : content.split(/([，。！？；：、\n\s]+)/);

  const parts: TokenPart[] = [];
  let lineStart = true;

  rawTokens.forEach((tok, idx) => {
    if (!tok) return;
    const isPunct = /^[\s，。！？；：、.,!?;:\n]+$/.test(tok);
    if (isPunct) {
      parts.push({ text: tok, masked: false, key: `p-${idx}` });
      if (/[。\n！？.!?]/.test(tok)) lineStart = true;
      return;
    }

    if (stage === 0) {
      parts.push({ text: tok, masked: false, key: `t-${idx}` });
      lineStart = false;
      return;
    }

    if (isEnglish) {
      let masked = false;
      if (stage === 1) masked = idx % 3 === 0 && tok.length > 2;
      else if (stage === 2) masked = idx % 3 !== 1 && tok.length > 1;
      else if (stage === 3) masked = !lineStart;
      parts.push({ text: tok, masked, key: `e-${idx}` });
      lineStart = false;
      return;
    }

    // Chinese clause: chunk into 2-char phrases for natural recall
    const chars = Array.from(tok);
    let pos = 0;
    while (pos < chars.length) {
      const chunkLen = stage === 3 && lineStart && pos === 0 ? 1 : Math.min(2, chars.length - pos);
      const chunk = chars.slice(pos, pos + chunkLen).join('');
      let masked = false;
      if (stage === 1) {
        masked = (pos / 2) % 3 === 1;
      } else if (stage === 2) {
        masked = pos > 0 && (pos / 2) % 3 !== 0;
      } else if (stage === 3) {
        masked = !(lineStart && pos === 0);
      }
      parts.push({ text: chunk, masked, key: `c-${idx}-${pos}` });
      pos += chunkLen;
    }
    lineStart = false;
  });

  return parts;
}

export function RecitationModule({ profile, onExit, onProfileUpdated }: RecitationModuleProps) {
  const [items, setItems] = useState<RecitationItem[]>([]);
  const [activeId, setActiveId] = useState<number | null>(null);
  const [stage, setStage] = useState<number>(1);
  const [revealedKeys, setRevealedKeys] = useState<Set<string>>(new Set());
  const [showAdd, setShowAdd] = useState(false);
  const [newTitle, setNewTitle] = useState('');
  const [newSubject, setNewSubject] = useState('语文');
  const [newContent, setNewContent] = useState('');
  const [notice, setNotice] = useState<string | null>(null);

  const ageGroup = profile.age <= 10 ? 'junior' : 'senior';

  const loadItems = async () => {
    const list = await api.listRecitations(profile.id, ageGroup);
    setItems(list);
    if (list.length > 0 && activeId === null) {
      setActiveId(list[0].id);
    }
  };

  useEffect(() => {
    loadItems();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [profile.id, ageGroup]);

  const activeItem = items.find((i) => i.id === activeId) || items[0] || null;

  const tokens = useMemo(() => {
    if (!activeItem) return [];
    return tokenizeForStage(activeItem.content, stage);
  }, [activeItem, stage]);

  const toggleReveal = (key: string) => {
    setRevealedKeys((prev) => {
      const next = new Set(prev);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      return next;
    });
  };

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newTitle.trim() || !newContent.trim()) return;
    const created = await api.createRecitation({
      profile_id: profile.id,
      title: newTitle.trim(),
      subject: newSubject,
      age_group: ageGroup,
      content: newContent.trim(),
    });
    setNewTitle('');
    setNewContent('');
    setShowAdd(false);
    await loadItems();
    setActiveId(created.id);
    setStage(0);
    setRevealedKeys(new Set());
    setNotice('已添加到背诵库！建议先用 L0 通读一遍，再逐步提高挖空比例。');
  };

  const handleReview = async (quality: number) => {
    if (!activeItem) return;
    sound.correct();
    const updated = await api.reviewRecitation(activeItem.id, profile.id, {
      quality,
      stage_completed: stage,
    });
    setItems((prev) => prev.map((it) => (it.id === updated.id ? updated : it)));
    onProfileUpdated();
    setNotice(
      quality >= 2
        ? `记录成功！下次复习已自动安排在 ${updated.interval_days} 天后（艾宾浩斯间隔重复）。`
        : '已标记为重点强化，12 小时后提醒再次巩固。',
    );
  };

  return (
    <div className="panel">
      <div className="arena-header">
        <div>
          <span className="tag">记忆舱 · 阶梯挖空 + 间隔重复</span>
          <h2 style={{ marginTop: '0.35rem' }}>真实课文高效背诵</h2>
        </div>
        <div style={{ display: 'flex', gap: '0.5rem' }}>
          <button id="btn-rec-add-toggle" className="btn btn-primary" onClick={() => setShowAdd((s) => !s)}>
            {showAdd ? '收起导入' : '+ 导入学校课文/考点'}
          </button>
          <button id="btn-rec-back" className="btn" onClick={onExit}>
            返回
          </button>
        </div>
      </div>

      {showAdd && (
        <form onSubmit={handleAdd} className="panel-subtle" style={{ marginBottom: '1.25rem', display: 'grid', gap: '0.75rem' }}>
          <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr', gap: '0.75rem' }}>
            <input
              id="input-rec-title"
              className="input"
              placeholder="标题（如：《木兰诗》第一段 / 历史考点）"
              value={newTitle}
              onChange={(e) => setNewTitle(e.target.value)}
              required
            />
            <select className="select" value={newSubject} onChange={(e) => setNewSubject(e.target.value)}>
              <option value="语文">语文</option>
              <option value="英语">英语</option>
              <option value="历史">历史</option>
              <option value="道法/政治">道法/政治</option>
              <option value="其他">其他</option>
            </select>
          </div>
          <textarea
            id="input-rec-content"
            className="textarea"
            placeholder="直接粘贴需要背诵的古诗、文言文、英语段落或知识点..."
            value={newContent}
            onChange={(e) => setNewContent(e.target.value)}
            required
          />
          <div>
            <button id="btn-rec-save" type="submit" className="btn btn-primary">
              保存并生成 4 级挖空
            </button>
          </div>
        </form>
      )}

      <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap', marginBottom: '1rem' }}>
        {items.map((item) => (
          <button
            key={item.id}
            type="button"
            className={`btn ${activeItem?.id === item.id ? 'btn-primary' : ''}`}
            onClick={() => {
              setActiveId(item.id);
              setRevealedKeys(new Set());
              setNotice(null);
            }}
          >
            {item.title}
            {item.due_now && <span className="tag tag-amber" style={{ marginLeft: '0.35rem' }}>待复习</span>}
          </button>
        ))}
      </div>

      {activeItem && (
        <div style={{ display: 'grid', gap: '1rem' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.5rem' }}>
            <div style={{ display: 'flex', gap: '0.4rem', flexWrap: 'wrap' }}>
              {STAGE_NAMES.map((label, idx) => (
                <button
                  key={label}
                  type="button"
                  className={`btn ${stage === idx ? 'btn-primary' : ''}`}
                  onClick={() => {
                    setStage(idx);
                    setRevealedKeys(new Set());
                  }}
                >
                  {label}
                </button>
              ))}
            </div>
            <span className="muted" style={{ fontSize: '0.84rem' }}>
              点击任意遮挡块可临时偷看提示 · 已复习 {activeItem.repetitions} 次
            </span>
          </div>

          <div className="recitation-text">
            {tokens.map((tok) =>
              tok.masked ? (
                <span
                  key={tok.key}
                  className={`cloze-blank ${revealedKeys.has(tok.key) ? 'revealed' : ''}`}
                  onClick={() => toggleReveal(tok.key)}
                  title="点击查看或隐藏"
                >
                  {tok.text}
                </span>
              ) : (
                <span key={tok.key}>{tok.text}</span>
              ),
            )}
          </div>

          {notice && <div className="feedback-banner feedback-ok">{notice}</div>}

          <div className="panel-subtle" style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '0.75rem' }}>
            <strong style={{ fontSize: '0.92rem' }}>刚才背诵得怎么样？（记录后自动安排下次复习时间）</strong>
            <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
              <button className="btn" onClick={() => handleReview(0)}>还需重看</button>
              <button className="btn" onClick={() => handleReview(1)}>有点磕绊</button>
              <button className="btn btn-primary" onClick={() => handleReview(2)}>顺利背出</button>
              <button className="btn btn-primary" onClick={() => handleReview(3)}>非常流畅</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
