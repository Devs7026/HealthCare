'use client';
import React, { useEffect, useState, useCallback } from 'react';

// ── Types ──────────────────────────────────────────────────────────────────
interface Insight {
  type: 'food-symptom-link' | 'nutrition' | 'pattern' | 'hydration' | 'lifestyle';
  severity: 'warning' | 'info' | 'success' | 'critical';
  title: string;
  detail: string;
}

interface AIRecommendations {
  insights: Insight[];
  foods_to_avoid: string[];
  foods_to_eat_more: string[];
  next_steps: string[];
  summary: string;
  generated_by: 'ai' | 'fallback';
  status?: string;
}

interface RecommendationsProps {
  totalCalories: number;
  loading: boolean;
  todayFoodCount?: number;
  onRefresh?: () => void;
}

// ── Colour / icon maps ─────────────────────────────────────────────────────
const SEVERITY_COLOR: Record<string, string> = {
  warning: '#f59e0b',
  info: '#6366f1',
  success: '#10b981',
  critical: '#f43f5e',
};

const SEVERITY_BG: Record<string, string> = {
  warning: 'rgba(245,158,11,0.09)',
  info: 'rgba(99,102,241,0.09)',
  success: 'rgba(16,185,129,0.09)',
  critical: 'rgba(244,63,94,0.09)',
};

const SEVERITY_BORDER: Record<string, string> = {
  warning: 'rgba(245,158,11,0.22)',
  info: 'rgba(99,102,241,0.22)',
  success: 'rgba(16,185,129,0.22)',
  critical: 'rgba(244,63,94,0.22)',
};

const TYPE_ICON: Record<string, string> = {
  'food-symptom-link': '🔗',
  nutrition: '🥗',
  pattern: '📊',
  hydration: '💧',
  lifestyle: '🏃',
};

// ── Skeleton helper ────────────────────────────────────────────────────────
const Skeleton = ({ h = 72 }: { h?: number }) => (
  <div
    className="skeleton"
    style={{ height: `${h}px`, borderRadius: '1rem', marginBottom: '0.75rem' }}
  />
);

// ── Main component ─────────────────────────────────────────────────────────
const Recommendations: React.FC<RecommendationsProps> = ({
  totalCalories,
  loading,
  todayFoodCount = 0,
  onRefresh,
}) => {
  const [aiRecs, setAiRecs] = useState<AIRecommendations | null>(null);
  const [aiLoading, setAiLoading] = useState(true);
  const [aiError, setAiError] = useState<string | null>(null);
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null);

  const fetchRecommendations = useCallback(async () => {
    setAiLoading(true);
    setAiError(null);
    try {
      const res = await fetch('http://127.0.0.1:8000/api/recommendations/', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({}),
      });
      if (!res.ok) throw new Error(`Server error ${res.status}`);
      const data: AIRecommendations = await res.json();
      setAiRecs(data);
      setLastUpdated(new Date());
    } catch (err) {
      setAiError(err instanceof Error ? err.message : 'Unknown error');
    } finally {
      setAiLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchRecommendations();
  }, [fetchRecommendations]);

  const handleRefresh = async () => {
    await fetchRecommendations();
    if (onRefresh) onRefresh();
  };

  const isLoading = loading || aiLoading;

  // ── Calorie status strip (retained from original) ──────────────────────
  const calorieStrip = (() => {
    if (todayFoodCount === 0 && (!totalCalories || isNaN(totalCalories))) {
      return { icon: '🍽️', text: 'No food logged today.', color: 'var(--text-muted)', bg: 'rgba(255,255,255,0.03)', border: 'rgba(255,255,255,0.07)' };
    }
    if (totalCalories === 0 && todayFoodCount > 0) {
      return { icon: '🍽️', text: `${todayFoodCount} meal${todayFoodCount > 1 ? 's' : ''} logged today — keep it up!`, color: '#22d3ee', bg: 'rgba(34,211,238,0.08)', border: 'rgba(34,211,238,0.2)' };
    }
    if (totalCalories < 2000) {
      return { icon: '⚡', text: `Only ${totalCalories} kcal today — consider a balanced snack or extra meal.`, color: '#f59e0b', bg: 'rgba(245,158,11,0.08)', border: 'rgba(245,158,11,0.2)' };
    }
    if (totalCalories > 3000) {
      return { icon: '🚶', text: `${totalCalories} kcal today — lighter meals for dinner are a good idea.`, color: '#f43f5e', bg: 'rgba(244,63,94,0.08)', border: 'rgba(244,63,94,0.2)' };
    }
    return { icon: '✅', text: `${totalCalories} kcal today — right in the healthy range!`, color: '#10b981', bg: 'rgba(16,185,129,0.08)', border: 'rgba(16,185,129,0.2)' };
  })();

  return (
    <div style={{ padding: '2rem 1rem', maxWidth: '720px', margin: '0 auto', width: '100%' }}>

      {/* ── Header ───────────────────────────────────────────────────────── */}
      <div
        className="animate-fade-in-down"
        style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: '1rem', marginBottom: '1.75rem' }}
      >
        <div>
          <span className="pill-badge mb-3 inline-flex">
            {aiRecs?.generated_by === 'ai' ? '✨ AI-Powered' : '📋 Basic Analysis'}
          </span>
          <h2 style={{ fontSize: '1.75rem', fontWeight: 900, letterSpacing: '-0.03em', color: 'var(--text-primary)', marginTop: '0.5rem' }}>
            Recommendations
          </h2>
          <p style={{ color: 'var(--text-secondary)', fontSize: '0.875rem', marginTop: '0.25rem' }}>
            {aiRecs?.generated_by === 'ai'
              ? 'Live AI analysis of your food logs & symptoms via Groq.'
              : 'Based on your food logs and symptom tracking.'}
            {lastUpdated && (
              <span style={{ marginLeft: '0.5rem', opacity: 0.6, fontSize: '0.78rem' }}>
                · updated {lastUpdated.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
              </span>
            )}
          </p>
        </div>
        <button
          onClick={handleRefresh}
          disabled={isLoading}
          style={{
            display: 'flex', alignItems: 'center', gap: '0.5rem',
            padding: '0.5rem 1rem', borderRadius: '0.75rem',
            border: '1px solid rgba(255,255,255,0.1)',
            background: 'rgba(255,255,255,0.05)',
            color: 'var(--text-secondary)', fontSize: '0.82rem', fontWeight: 600,
            cursor: isLoading ? 'not-allowed' : 'pointer',
            transition: 'all 0.2s ease',
          }}
        >
          <span style={{ display: 'inline-block', animation: isLoading ? 'spin 1s linear infinite' : 'none' }}>🔄</span>
          {isLoading ? 'Analysing…' : 'Refresh Advice'}
        </button>
      </div>

      {/* ── Calorie strip ─────────────────────────────────────────────────── */}
      <div
        style={{
          display: 'flex', gap: '0.875rem', padding: '0.9rem 1.1rem',
          borderRadius: '0.875rem', marginBottom: '1.5rem',
          background: calorieStrip.bg, border: `1px solid ${calorieStrip.border}`,
        }}
      >
        <span style={{ fontSize: '1.25rem', flexShrink: 0 }}>{calorieStrip.icon}</span>
        <p style={{ fontSize: '0.875rem', lineHeight: 1.6, color: calorieStrip.color, margin: 0, fontWeight: 500 }}>
          {calorieStrip.text}
        </p>
      </div>

      {/* ── Summary banner ────────────────────────────────────────────────── */}
      {isLoading ? (
        <Skeleton h={56} />
      ) : aiRecs?.summary ? (
        <div
          style={{
            padding: '1rem 1.25rem', borderRadius: '1rem', marginBottom: '1.5rem',
            background: 'linear-gradient(135deg, rgba(99,102,241,0.12), rgba(168,85,247,0.08))',
            border: '1px solid rgba(99,102,241,0.2)',
          }}
        >
          <p style={{ fontSize: '0.9rem', lineHeight: 1.65, color: 'var(--text-primary)', margin: 0 }}>
            <strong style={{ color: '#a5b4fc' }}>AI Summary: </strong>
            {aiRecs.summary}
          </p>
        </div>
      ) : null}

      {/* ── Error state ───────────────────────────────────────────────────── */}
      {!isLoading && aiError && (
        <div
          style={{
            padding: '1.25rem', borderRadius: '1rem', marginBottom: '1.5rem',
            background: 'rgba(244,63,94,0.07)', border: '1px solid rgba(244,63,94,0.2)',
            textAlign: 'center', color: '#f43f5e', fontSize: '0.875rem',
          }}
        >
          ⚠️ Could not reach AI service: {aiError}. Showing cached data if available.
        </div>
      )}

      {/* ── Insights ──────────────────────────────────────────────────────── */}
      <h3 style={{ fontSize: '0.78rem', fontWeight: 700, color: 'var(--text-secondary)', letterSpacing: '0.08em', textTransform: 'uppercase', marginBottom: '0.875rem' }}>
        Insights
      </h3>
      <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem', marginBottom: '2rem' }}>
        {isLoading
          ? [1, 2, 3].map(i => <Skeleton key={i} h={80} />)
          : (aiRecs?.insights ?? []).map((ins, idx) => (
            <div
              key={idx}
              className={`animate-fade-in-up delay-${(idx + 1) * 100}`}
              style={{
                display: 'flex', gap: '1rem', padding: '1.1rem 1.25rem',
                borderRadius: '1rem',
                background: SEVERITY_BG[ins.severity] ?? 'rgba(255,255,255,0.04)',
                border: `1px solid ${SEVERITY_BORDER[ins.severity] ?? 'rgba(255,255,255,0.08)'}`,
              }}
            >
              <span style={{ fontSize: '1.4rem', flexShrink: 0, marginTop: '0.1rem' }}>
                {TYPE_ICON[ins.type] ?? '💡'}
              </span>
              <div>
                <p style={{ fontSize: '0.875rem', fontWeight: 700, color: SEVERITY_COLOR[ins.severity] ?? 'var(--text-primary)', margin: '0 0 0.25rem' }}>
                  {ins.title}
                </p>
                <p style={{ fontSize: '0.84rem', lineHeight: 1.6, color: 'var(--text-secondary)', margin: 0 }}>
                  {ins.detail}
                </p>
              </div>
            </div>
          ))
        }
        {!isLoading && (aiRecs?.insights ?? []).length === 0 && !aiError && (
          <div style={{ padding: '2rem', textAlign: 'center', borderRadius: '1rem', background: 'rgba(255,255,255,0.03)', border: '1px solid rgba(255,255,255,0.07)', color: 'var(--text-muted)', fontSize: '0.875rem' }}>
            Log meals and symptoms to receive personalised AI insights.
          </div>
        )}
      </div>

      {/* ── Foods grid ────────────────────────────────────────────────────── */}
      {isLoading ? (
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem', marginBottom: '2rem' }}>
          <Skeleton h={120} />
          <Skeleton h={120} />
        </div>
      ) : (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: '1rem', marginBottom: '2rem' }}>
          {/* Foods to avoid */}
          <div style={{ padding: '1.25rem', borderRadius: '1rem', background: 'rgba(244,63,94,0.06)', border: '1px solid rgba(244,63,94,0.18)' }}>
            <h4 style={{ fontSize: '0.875rem', fontWeight: 700, color: '#f43f5e', marginBottom: '0.75rem', display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
              🚫 Foods to Avoid
            </h4>
            {(aiRecs?.foods_to_avoid ?? []).length > 0 ? (
              <ul style={{ margin: 0, paddingLeft: '1.1rem', display: 'flex', flexDirection: 'column', gap: '0.35rem' }}>
                {aiRecs!.foods_to_avoid.map((f, i) => (
                  <li key={i} style={{ fontSize: '0.84rem', color: 'var(--text-secondary)', lineHeight: 1.5 }}>{f}</li>
                ))}
              </ul>
            ) : (
              <p style={{ fontSize: '0.84rem', color: 'var(--text-muted)', margin: 0 }}>Nothing flagged yet — keep logging!</p>
            )}
          </div>

          {/* Foods to eat more */}
          <div style={{ padding: '1.25rem', borderRadius: '1rem', background: 'rgba(16,185,129,0.06)', border: '1px solid rgba(16,185,129,0.18)' }}>
            <h4 style={{ fontSize: '0.875rem', fontWeight: 700, color: '#10b981', marginBottom: '0.75rem', display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
              ✅ Eat More of These
            </h4>
            {(aiRecs?.foods_to_eat_more ?? []).length > 0 ? (
              <ul style={{ margin: 0, paddingLeft: '1.1rem', display: 'flex', flexDirection: 'column', gap: '0.35rem' }}>
                {aiRecs!.foods_to_eat_more.map((f, i) => (
                  <li key={i} style={{ fontSize: '0.84rem', color: 'var(--text-secondary)', lineHeight: 1.5 }}>{f}</li>
                ))}
              </ul>
            ) : (
              <p style={{ fontSize: '0.84rem', color: 'var(--text-muted)', margin: 0 }}>Log more meals to get food suggestions.</p>
            )}
          </div>
        </div>
      )}

      {/* ── Next steps ────────────────────────────────────────────────────── */}
      {!isLoading && (aiRecs?.next_steps ?? []).length > 0 && (
        <div style={{ padding: '1.25rem', borderRadius: '1rem', background: 'rgba(99,102,241,0.06)', border: '1px solid rgba(99,102,241,0.18)', marginBottom: '2rem' }}>
          <h4 style={{ fontSize: '0.875rem', fontWeight: 700, color: '#818cf8', marginBottom: '0.875rem', display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
            📋 Recommended Next Steps
          </h4>
          <ol style={{ margin: 0, paddingLeft: '1.25rem', display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
            {aiRecs!.next_steps.map((step, i) => (
              <li key={i} style={{ fontSize: '0.85rem', color: 'var(--text-secondary)', lineHeight: 1.6 }}>
                {step}
              </li>
            ))}
          </ol>
        </div>
      )}
      {isLoading && <Skeleton h={110} />}

      {/* ── Static wellness tips ──────────────────────────────────────────── */}
      <h3 style={{ fontSize: '0.78rem', fontWeight: 700, color: 'var(--text-secondary)', letterSpacing: '0.08em', textTransform: 'uppercase', marginBottom: '0.875rem' }}>
        General Wellness Tips
      </h3>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: '0.75rem' }}>
        {[
          { icon: '🥤', text: 'Drink 8 glasses of water daily to stay hydrated and energised.' },
          { icon: '🥦', text: 'Fill half your plate with vegetables and fruits at every meal.' },
          { icon: '😴', text: 'Quality sleep of 7–9 hours helps regulate appetite hormones.' },
          { icon: '🏃', text: 'Aim for 30 minutes of moderate exercise most days of the week.' },
        ].map((tip, i) => (
          <div
            key={i}
            className={`animate-fade-in-up delay-${(i + 3) * 100}`}
            style={{
              display: 'flex', gap: '0.875rem', padding: '1rem 1.25rem',
              borderRadius: '0.875rem',
              background: 'rgba(255,255,255,0.03)',
              border: '1px solid rgba(255,255,255,0.06)',
            }}
          >
            <span style={{ fontSize: '1.25rem', flexShrink: 0 }}>{tip.icon}</span>
            <p style={{ fontSize: '0.84rem', lineHeight: 1.6, color: 'var(--text-secondary)', margin: 0 }}>{tip.text}</p>
          </div>
        ))}
      </div>
    </div>
  );
};

export default Recommendations;
