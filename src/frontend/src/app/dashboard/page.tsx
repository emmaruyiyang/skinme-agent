'use client';

import { useState, useEffect, MouseEvent } from 'react';
import { useRouter } from 'next/navigation';
import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { useAuth } from '@/contexts/AuthContext';
import { useLanguage } from '@/contexts/LanguageContext';
import { useTranslations } from '@/locales/translations';
import { DashboardLayout } from '@/components/layout/DashboardLayout';
import Link from 'next/link';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import BackButton from '@/components/ui/back-button';

// Type definitions
interface HistoryRecord {
    id: number;
    type: 'analysis' | 'condition';
    title: string;
    date: string;
    condition: string;
    hasImage?: boolean;
    imagePreview?: string | null;
    analysis?: {
        skinType?: string;
        concerns?: string[];
        summary?: string | null;
    } | null;
    weather?: {
        temp: string;
        humidity?: string;
        desc: string;
    } | null;
}

interface Stats {
    totalQueries: number;
    totalAnalyses: number;
    lastActivity: string | null;
}

export default function DashboardPage() {
    const { user, isAuthenticated } = useAuth();
    const { language } = useLanguage();
    const t = useTranslations(language);
    const router = useRouter();
    const [history, setHistory] = useState<HistoryRecord[]>([]);
    const [selectedRecord, setSelectedRecord] = useState<HistoryRecord | null>(null);
    const [stats, setStats] = useState<Stats>({
        totalQueries: 0,
        totalAnalyses: 0,
        lastActivity: null
    });

    // Check login status
    useEffect(() => {
        if (!isAuthenticated()) {
            router.push('/login');
        }
    }, [isAuthenticated, router]);

    // Load history records
    useEffect(() => {
        loadHistory();
    }, []);

    const loadHistory = (): void => {
        // Load all history records from localStorage
        const skinAnalysisHistory = JSON.parse(localStorage.getItem('skinAnalysisHistory') || '[]');
        const skinConditions = JSON.parse(localStorage.getItem('skinConditions') || '[]');

        // Merge all records
        const allRecords: HistoryRecord[] = [
            ...skinAnalysisHistory.map((item: any) => ({
                ...item,
                type: 'analysis' as const,
                title: item.condition || t.dashboardAIAnalysis,
                date: item.date
            })),
            ...skinConditions.map((item: any) => ({
                ...item,
                type: 'condition' as const,
                title: item.condition,
                date: item.date
            }))
        ];

        // Sort by date
        allRecords.sort((a, b) => new Date(b.date).getTime() - new Date(a.date).getTime());

        setHistory(allRecords);

        // Calculate statistics
        setStats({
            totalQueries: skinConditions.length,
            totalAnalyses: skinAnalysisHistory.length,
            lastActivity: allRecords[0]?.date || null
        });
    };

    const deleteRecord = (id: number): void => {
        // Delete from localStorage
        const skinAnalysisHistory = JSON.parse(localStorage.getItem('skinAnalysisHistory') || '[]');
        const skinConditions = JSON.parse(localStorage.getItem('skinConditions') || '[]');

        const updatedAnalysis = skinAnalysisHistory.filter((item: any) => item.id !== id);
        const updatedConditions = skinConditions.filter((item: any) => item.id !== id);

        localStorage.setItem('skinAnalysisHistory', JSON.stringify(updatedAnalysis));
        localStorage.setItem('skinConditions', JSON.stringify(updatedConditions));

        // Reload
        loadHistory();
        if (selectedRecord?.id === id) {
            setSelectedRecord(null);
        }
    };

    if (!user) {
        return null; // Or show loading
    }

    return (
        <DashboardLayout>
            <div className="h-full flex flex-col">
                {/* Header */}
                <div className="mb-6 flex-shrink-0">
                    <div className="mb-2">
                        <BackButton label={t.back} fallback="/app" />
                    </div>
                    <h1 className="text-2xl font-medium text-slate-900 mb-2">
                        {t.dashboardTitle}
                    </h1>
                    <p className="text-sm text-slate-500">
                        {t.dashboardWelcome}, {user.name || user.email}
                    </p>
                </div>

                {/* Stats Cards */}
                <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mb-8">
                    <Card className="p-6 bg-card hover:shadow-lg transition-shadow">
                        <div className="flex items-center gap-4">
                            <div className="w-14 h-14 rounded-2xl bg-gradient-to-br from-slate-600 to-slate-700 flex items-center justify-center shadow-card">
                                <span className="text-2xl">📝</span>
                            </div>
                            <div>
                                <p className="text-xs text-slate-500 uppercase tracking-wide mb-1">{t.dashboardSkinRecords}</p>
                                <p className="text-3xl font-medium text-slate-900">
                                    {stats.totalQueries}
                                </p>
                            </div>
                        </div>
                    </Card>

                    <Card className="p-6 bg-card hover:shadow-lg transition-shadow">
                        <div className="flex items-center gap-4">
                            <div className="w-14 h-14 rounded-2xl bg-gradient-to-br from-cyan-50 to-blue-100 flex items-center justify-center shadow-card">
                                <span className="text-2xl">🤖</span>
                            </div>
                            <div>
                                <p className="text-xs text-slate-500 uppercase tracking-wide mb-1">{t.dashboardAIAnalysis}</p>
                                <p className="text-3xl font-medium text-slate-900">
                                    {stats.totalAnalyses}
                                </p>
                            </div>
                        </div>
                    </Card>

                    <Card className="p-6 bg-card hover:shadow-lg transition-shadow">
                        <div className="flex items-center gap-4">
                            <div className="w-14 h-14 rounded-2xl bg-gradient-to-br from-rose-50 to-pink-100 flex items-center justify-center shadow-card">
                                <span className="text-2xl">📅</span>
                            </div>
                            <div>
                                <p className="text-xs text-slate-500 uppercase tracking-wide mb-1">{t.dashboardLastActivity}</p>
                                <p className="text-base font-medium text-slate-900">
                                    {stats.lastActivity
                                        ? new Date(stats.lastActivity).toLocaleDateString(language === 'zh' ? 'zh-CN' : 'en-US')
                                        : t.dashboardNoActivity}
                                </p>
                            </div>
                        </div>
                    </Card>
                </div>

                {/* History List */}
                <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 flex-1 min-h-0">
                    {/* Left: List */}
                    <div className="min-h-0 flex flex-col">
                        <Card className="p-6 bg-card flex-1 min-h-0 flex flex-col shadow-card hover:shadow-lg transition-shadow">
                            <div className="flex items-center justify-between mb-6 flex-shrink-0">
                                <h2 className="text-2xl font-medium text-slate-900">
                                    {t.dashboardHistory}
                                </h2>
                                <Link href="/history">
                                    <Button variant="outline" size="sm" className="gap-2 hover:bg-slate-100">
                                        📅 View History
                                    </Button>
                                </Link>
                            </div>

                            {history.length === 0 ? (
                                <div className="text-center py-16 flex-1 flex flex-col items-center justify-center">
                                    <div className="text-6xl mb-4">📭</div>
                                    <p className="text-slate-500 text-lg mb-4">
                                        {t.dashboardNoRecords}
                                    </p>
                                    <Link href="/app">
                                        <Button className="bg-gradient-to-r from-slate-600 to-slate-700 hover:from-slate-700 hover:to-slate-800 shadow-card">
                                            {t.dashboardStartUsing}
                                        </Button>
                                    </Link>
                                </div>
                            ) : (
                                <div className="space-y-3 overflow-y-auto flex-1 min-h-0">
                                    {history.map((record) => (
                                        <div
                                            key={record.id}
                                            onClick={() => setSelectedRecord(record)}
                                            className={`p-4 rounded-lg border-2 cursor-pointer transition-all ${
                                                selectedRecord?.id === record.id
                                                    ? 'border-slate-400 bg-gradient-to-br from-slate-50 to-slate-100'
                                                    : 'border-slate-200 hover:border-slate-300 hover:bg-slate-50'
                                            }`}
                                        >
                                            <div className="flex items-start justify-between">
                                                <div className="flex-1">
                                                    <div className="flex items-center gap-2 mb-2">
                                                        <Badge
                                                            variant={record.type === 'analysis' ? 'default' : 'secondary'}
                                                            className={
                                                                record.type === 'analysis'
                                                                    ? 'bg-slate-600'
                                                                    : 'bg-rose-300 text-rose-900'
                                                            }
                                                        >
                                                            {record.type === 'analysis' ? t.aiAnalysisTag : t.photoTag}
                                                        </Badge>
                                                        {record.hasImage && (
                                                            <Badge variant="outline">Has Image</Badge>
                                                        )}
                                                    </div>
                                                    <h3 className="font-medium text-slate-900 line-clamp-2">
                                                        {record.title}
                                                    </h3>
                                                    <p className="text-xs text-slate-500 mt-1">
                                                        {new Date(record.date).toLocaleString(language === 'zh' ? 'zh-CN' : 'en-US')}
                                                    </p>
                                                </div>
                                                <button
                                                    onClick={(e: MouseEvent<HTMLButtonElement>) => {
                                                        e.stopPropagation();
                                                        deleteRecord(record.id);
                                                    }}
                                                    className="text-red-500 hover:text-red-700 ml-2"
                                                >
                                                    🗑️
                                                </button>
                                            </div>
                                        </div>
                                    ))}
                                </div>
                            )}
                        </Card>
                    </div>

                    {/* Right: Detail */}
                    <div className="min-h-0">
                        <Card className="p-6 bg-card sticky top-4 max-h-[calc(100vh-8rem)] overflow-y-auto shadow-card hover:shadow-lg transition-shadow">
                            <h2 className="text-2xl font-medium mb-6 text-slate-900">
                                {t.dashboardDetails}
                            </h2>

                            {!selectedRecord ? (
                                <div className="text-center py-16">
                                    <div className="text-6xl mb-4">👈</div>
                                    <p className="text-slate-500">
                                        {t.dashboardClickToView}
                                    </p>
                                </div>
                            ) : (
                                <div className="space-y-6">
                                    {/* Title & Date */}
                                    <div>
                                        <div className="flex items-center gap-2 mb-2">
                                            <Badge
                                                variant={selectedRecord.type === 'analysis' ? 'default' : 'secondary'}
                                                className={
                                                    selectedRecord.type === 'analysis'
                                                        ? 'bg-slate-600'
                                                        : 'bg-rose-300 text-rose-900'
                                                }
                                            >
                                                {selectedRecord.type === 'analysis' ? t.aiAnalysisTag : t.photoTag}
                                            </Badge>
                                            {selectedRecord.hasImage && (
                                                <Badge variant="outline">📷 Has Image</Badge>
                                            )}
                                        </div>
                                        <h3 className="text-xl font-medium text-slate-900 mb-2">
                                            {selectedRecord.title}
                                        </h3>
                                        <p className="text-sm text-slate-500">
                                            {new Date(selectedRecord.date).toLocaleString(language === 'zh' ? 'zh-CN' : 'en-US')}
                                        </p>
                                    </div>

                                    {/* Content */}
                                    <div className="bg-slate-50 p-4 rounded-lg">
                                        <h4 className="font-medium text-slate-700 mb-2">
                                            {t.dashboardContent}
                                        </h4>
                                        <p className="text-slate-800 whitespace-pre-wrap">
                                            {selectedRecord.condition}
                                        </p>
                                    </div>

                                    {/* AI Analysis */}
                                    {selectedRecord.analysis && (
                                        <div className="bg-gradient-to-br from-slate-50 to-slate-100 p-4 rounded-lg border-2 border-slate-200">
                                            <h4 className="font-medium text-slate-800 mb-3">
                                                {t.dashboardAnalysisResults}
                                            </h4>
                                            {selectedRecord.analysis.skinType && (
                                                <div className="mb-3">
                                                    <span className="text-sm font-medium text-slate-700">
                                                        {t.dashboardSkinType}
                                                    </span>
                                                    <span className="text-sm text-slate-900 ml-2">
                                                        {selectedRecord.analysis.skinType}
                                                    </span>
                                                </div>
                                            )}
                                            {selectedRecord.analysis.concerns && selectedRecord.analysis.concerns.length > 0 && (
                                                <div className="mb-3">
                                                    <span className="text-sm font-medium text-slate-700">
                                                        {t.dashboardConcerns}
                                                    </span>
                                                    <div className="flex flex-wrap gap-2 mt-2">
                                                    {selectedRecord.analysis.concerns.map((concern, idx) => (
                                                            <Badge key={idx} variant="outline">
                                                                {concern}
                                                            </Badge>
                                                        ))}
                                                    </div>
                                                </div>
                                            )}
                                            {selectedRecord.analysis.summary && (
                                                <div>
                                                    <span className="text-sm font-medium text-slate-700">
                                                        {t.dashboardSummary}
                                                    </span>
                                                    <div className="prose prose-sm mt-2 max-w-none">
                                                        <ReactMarkdown remarkPlugins={[remarkGfm]}>
                                                            {selectedRecord.analysis.summary}
                                                        </ReactMarkdown>
                                                    </div>
                                                </div>
                                            )}
                                        </div>
                                    )}

                                    {/* Weather */}
                                    {selectedRecord.weather && (
                                        <div className="bg-gradient-to-br from-sky-200 via-blue-300 to-indigo-300 p-4 rounded-lg text-blue-900">
                                            <h4 className="font-medium mb-2">
                                                {t.dashboardWeatherInfo}
                                            </h4>
                                            <p className="text-sm">
                                                🌡️ {t.dashboardTemp}: {selectedRecord.weather.temp}°C
                                            </p>
                                            <p className="text-sm">
                                                ☁️ {t.dashboardCondition}: {selectedRecord.weather.desc}
                                            </p>
                                            {selectedRecord.weather.humidity && (
                                                <p className="text-sm">
                                                    💧 {t.dashboardHumidity}: {selectedRecord.weather.humidity}%
                                                </p>
                                            )}
                                        </div>
                                    )}
                                </div>
                            )}
                        </Card>
                    </div>
                </div>
            </div>
        </DashboardLayout>
    );
}
