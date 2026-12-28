/**
 * app.js
 * Multi-subject quiz app: Practice, Exam simulation, Mistakes review, Archive.
 */

(function () {
  'use strict';

  const STORAGE_ACTIVE_SUBJECT = 'iulm_quiz_active_subject';
  const STORAGE_KNOWN_DEFAULT = 'iulm_quiz_known_default';
  const FILTER_BOOKMARKED = '__BOOKMARKED__';
  const FILTER_NOTES = '__NOTES__';
  const ARCHIVE_PAGE_SIZE = 50;
  const LETTERS = ['A', 'B', 'C', 'D', 'E', 'F'];

  function escapeHtml(value) {
    return String(value ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function shuffleArray(items) {
    const arr = items.slice();
    for (let i = arr.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      [arr[i], arr[j]] = [arr[j], arr[i]];
    }
    return arr;
  }

  class QuizApp {
    constructor() {
      this.catalog = this.buildCatalogFallback();
      this.databases = window.QUIZ_DATABASES || {
        neuromarketing: window.NEUROMARKETING_DB || []
      };

      this.currentSubject = null;
      this.rawDatabase = [];
      this.currentView = 'practice';

      // Filters
      this.selectedFilter = 'ALL';
      this.searchQuery = '';
      this.filteredQuestions = [];

      // Practice state
      this.currentIndex = 0;
      this.shuffledOptions = [];
      this.practiceAnswered = false;
      this.sessionAnswered = 0;
      this.sessionCorrect = 0;

      // Per-subject persisted maps
      this.mistakes = {};
      this.bookmarks = {};

      // Archive pagination
      this.archiveLimit = ARCHIVE_PAGE_SIZE;

      // Exam state
      this.examState = this.createEmptyExamState(30, 30, 18);
      this.examReviewFilter = 'wrong';

      // Interactive mistakes quiz state
      this.mistakesQuiz = {
        active: false,
        queue: [],
        index: 0,
        options: [],
        answered: false
      };

      this.init();
    }

    createEmptyExamState(questionCount, durationMinutes, passScore) {
      return {
        active: false,
        submitted: false,
        questions: [],
        answers: {},
        currentIndex: 0,
        questionCount,
        durationMinutes,
        passScore,
        timeLeft: durationMinutes * 60,
        timerInterval: null
      };
    }

    buildCatalogFallback() {
      if (
        window.QUIZ_CATALOG &&
        Array.isArray(window.QUIZ_CATALOG.subjects) &&
        window.QUIZ_CATALOG.subjects.length > 0
      ) {
        return window.QUIZ_CATALOG;
      }
      return {
        defaultSubject: 'neuromarketing',
        subjects: [
          {
            id: 'neuromarketing',
            name: 'Neuromarketing',
            shortName: 'Neuromarketing',
            status: 'completed',
            exam: { questionCount: 30, durationMinutes: 30, passScore: 18 }
          }
        ]
      };
    }

    resolveInitialSubjectId() {
      const subjects = this.catalog.subjects || [];
      const validIds = new Set(subjects.map(s => s.id));
      const catalogDefault = validIds.has(this.catalog.defaultSubject)
        ? this.catalog.defaultSubject
        : (subjects[0] ? subjects[0].id : 'neuromarketing');

      const params = new URLSearchParams(window.location.search);
      const paramSubject = params.get('subject');
      if (paramSubject && validIds.has(paramSubject)) {
        return paramSubject;
      }

      const knownDefault = localStorage.getItem(STORAGE_KNOWN_DEFAULT);
      if (knownDefault !== catalogDefault) {
        localStorage.setItem(STORAGE_KNOWN_DEFAULT, catalogDefault);
        localStorage.setItem(STORAGE_ACTIVE_SUBJECT, catalogDefault);
        return catalogDefault;
      }

      const savedActive = localStorage.getItem(STORAGE_ACTIVE_SUBJECT);
      if (savedActive && validIds.has(savedActive)) {
        return savedActive;
      }

      return catalogDefault;
    }

    init() {
      const savedTheme = localStorage.getItem('nm_theme') || 'dark';
      document.documentElement.setAttribute('data-theme', savedTheme);

      this.buildSubjectSelector();
      this.switchSubject(this.resolveInitialSubjectId(), { persist: false });
      document.addEventListener('keydown', e => this.handleKeydown(e));
    }

    buildSubjectSelector() {
      const select = document.getElementById('subject-selector');
      if (!select) return;
      const defaultId = this.catalog.defaultSubject;
      const subjects = (this.catalog.subjects || []).slice().sort((a, b) => {
        if (a.id === defaultId) return -1;
        if (b.id === defaultId) return 1;
        const aDone = a.status === 'completed' ? 1 : 0;
        const bDone = b.status === 'completed' ? 1 : 0;
        return aDone - bDone;
      });
      const showStatus = subjects.length > 1;
      select.innerHTML = subjects
        .map(s => {
          const count = typeof s.questionCount === 'number'
            ? s.questionCount
            : (this.databases[s.id] ? this.databases[s.id].length : 0);
          const suffix = showStatus && s.status === 'completed' ? ' · completato' : '';
          return `<option value="${escapeHtml(s.id)}">${escapeHtml(s.shortName || s.name)} (${count})${suffix}</option>`;
        })
        .join('');
    }

    switchSubject(subjectId, options = { persist: true }) {
      const subjects = this.catalog.subjects || [];
      const subject = subjects.find(s => s.id === subjectId) || subjects[0];
      if (!subject) return;

      if (this.examState.timerInterval) {
        clearInterval(this.examState.timerInterval);
      }

      this.currentSubject = subject;
      this.rawDatabase = Array.isArray(this.databases[subject.id]) ? this.databases[subject.id] : [];

      if (options.persist !== false) {
        localStorage.setItem(STORAGE_ACTIVE_SUBJECT, subject.id);
      }

      const selector = document.getElementById('subject-selector');
      if (selector && selector.value !== subject.id) {
        selector.value = subject.id;
      }

      const examCfg = subject.exam || {};
      this.examState = this.createEmptyExamState(
        examCfg.questionCount || 30,
        examCfg.durationMinutes || 30,
        examCfg.passScore || 18
      );

      this.selectedFilter = 'ALL';
      this.searchQuery = '';
      this.sessionAnswered = 0;
      this.sessionCorrect = 0;
      this.archiveLimit = ARCHIVE_PAGE_SIZE;
      this.mistakesQuiz = { active: false, queue: [], index: 0, options: [], answered: false };

      const searchInput = document.getElementById('global-search-input');
      if (searchInput) searchInput.value = '';
      const clearBtn = document.getElementById('btn-clear-search');
      if (clearBtn) clearBtn.style.display = 'none';

      this.mistakes = this.loadMistakes(subject.id);
      this.bookmarks = this.loadBookmarks(subject.id);

      document.title = `${subject.shortName || subject.name} — Quiz`;
      this.updateMistakesBadge();
      this.updateExamStartSummary();
      this.buildFilterPills();
      this.applyFilters();
      this.switchView(this.currentView);
    }

    toggleTheme() {
      const current = document.documentElement.getAttribute('data-theme') || 'dark';
      const next = current === 'dark' ? 'light' : 'dark';
      document.documentElement.setAttribute('data-theme', next);
      localStorage.setItem('nm_theme', next);
    }

    switchView(viewName) {
      this.currentView = viewName;

      document.querySelectorAll('.tab-btn').forEach(btn => btn.classList.remove('active'));
      const activeBtn = document.getElementById(`tab-${viewName}`);
      if (activeBtn) activeBtn.classList.add('active');

      document.getElementById('view-practice').style.display = viewName === 'practice' ? 'flex' : 'none';
      document.getElementById('view-exam').style.display = viewName === 'exam' ? 'flex' : 'none';
      document.getElementById('view-mistakes').style.display = viewName === 'mistakes' ? 'flex' : 'none';
      document.getElementById('view-archive').style.display = viewName === 'archive' ? 'flex' : 'none';

      document.getElementById('filter-section').style.display =
        (viewName === 'practice' || viewName === 'archive') ? 'flex' : 'none';

      if (viewName === 'practice') {
        this.renderPracticeCard();
      } else if (viewName === 'exam') {
        this.renderExamViewState();
      } else if (viewName === 'mistakes') {
        this.renderMistakesView();
      } else if (viewName === 'archive') {
        this.renderArchiveList();
      }
    }

    /* -------------------------------------------------------------
       Data helpers & Filters
       ------------------------------------------------------------- */
    getLanguagePool() {
      return this.rawDatabase.filter(q => !q.lang || q.lang === 'it');
    }

    getQuestionKey(q) {
      return q.uid || q.id || (q.question || '').substring(0, 60);
    }

    hasDiscrepancyNote(q) {
      return Boolean(q.is_critical && q.discrepancy_info);
    }

    buildFilterPills() {
      const container = document.getElementById('topic-chips-container');
      if (!container) return;

      const pool = this.getLanguagePool();
      const bookmarkedCount = pool.filter(q => Boolean(this.bookmarks[this.getQuestionKey(q)])).length;
      const notesCount = pool.filter(q => this.hasDiscrepancyNote(q)).length;

      const topicCounts = {};
      pool.forEach(q => {
        const topic = q.topic || 'Generale';
        topicCounts[topic] = (topicCounts[topic] || 0) + 1;
      });
      const topics = Object.keys(topicCounts).sort();

      const pillHtml = (value, label, count, extraClass = '') => {
        const active = this.selectedFilter === value ? 'active' : '';
        const safeVal = value.replace(/\\/g, '\\\\').replace(/'/g, "\\'");
        return `<button type="button" class="pill-btn ${extraClass} ${active}" onclick="window.app.onFilterChange('${safeVal}')">${escapeHtml(label)} <span class="pill-count">${count}</span></button>`;
      };

      const parts = [pillHtml('ALL', 'Tutte', pool.length)];
      if (bookmarkedCount > 0 || this.selectedFilter === FILTER_BOOKMARKED) {
        parts.push(pillHtml(FILTER_BOOKMARKED, 'Salvate', bookmarkedCount));
      }
      if (notesCount > 0) {
        parts.push(pillHtml(FILTER_NOTES, 'Note appunti', notesCount, 'warning'));
      }
      if (topics.length > 1) {
        topics.forEach(topic => parts.push(pillHtml(topic, topic, topicCounts[topic])));
      }

      container.innerHTML = parts.join('');
    }

    onFilterChange(value) {
      this.selectedFilter = value;
      this.archiveLimit = ARCHIVE_PAGE_SIZE;
      this.buildFilterPills();
      this.applyFilters();
    }

    onSearchInput(val) {
      this.searchQuery = val.trim().toLowerCase();
      this.archiveLimit = ARCHIVE_PAGE_SIZE;
      const clearBtn = document.getElementById('btn-clear-search');
      if (clearBtn) clearBtn.style.display = this.searchQuery ? 'inline-flex' : 'none';
      this.applyFilters();
    }

    clearSearch() {
      const input = document.getElementById('global-search-input');
      if (input) input.value = '';
      this.onSearchInput('');
      if (input) input.focus();
    }

    applyFilters() {
      const pool = this.getLanguagePool();
      this.filteredQuestions = pool.filter(q => {
        if (this.selectedFilter === FILTER_BOOKMARKED) {
          if (!this.bookmarks[this.getQuestionKey(q)]) return false;
        } else if (this.selectedFilter === FILTER_NOTES) {
          if (!this.hasDiscrepancyNote(q)) return false;
        } else if (this.selectedFilter !== 'ALL') {
          if ((q.topic || 'Generale') !== this.selectedFilter) return false;
        }

        if (this.searchQuery) {
          const inQ = (q.question || '').toLowerCase().includes(this.searchQuery);
          const inOpts = Array.isArray(q.options) &&
            q.options.some(opt => String(opt).toLowerCase().includes(this.searchQuery));
          const inAns = q.correct_answer &&
            String(q.correct_answer).toLowerCase().includes(this.searchQuery);
          if (!inQ && !inOpts && !inAns) return false;
        }
        return true;
      });

      this.currentIndex = 0;
      if (this.currentView === 'practice') {
        this.renderPracticeCard();
      } else if (this.currentView === 'archive') {
        this.renderArchiveList();
      }
    }

    /* -------------------------------------------------------------
       Keyboard Shortcuts
       ------------------------------------------------------------- */
    handleKeydown(event) {
      if (event.metaKey || event.ctrlKey || event.altKey) return;
      const tag = (event.target && event.target.tagName) || '';
      if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return;

      const key = event.key;
      const lower = key.toLowerCase();
      let optionIdx = -1;
      if (key >= '1' && key <= '6') {
        optionIdx = Number(key) - 1;
      } else if (lower >= 'a' && lower <= 'f' && key.length === 1) {
        optionIdx = lower.charCodeAt(0) - 97;
      }

      if (this.currentView === 'practice') {
        if (optionIdx !== -1 && !this.practiceAnswered && optionIdx < this.shuffledOptions.length) {
          const q = this.filteredQuestions[this.currentIndex];
          if (q && Array.isArray(q.options) && q.options.length >= 2) {
            event.preventDefault();
            this.handleOptionClick(optionIdx);
          }
        } else if (key === 'ArrowRight' || (key === 'Enter' && this.practiceAnswered)) {
          event.preventDefault();
          this.nextQuestion();
        } else if (key === 'ArrowLeft') {
          event.preventDefault();
          this.prevQuestion();
        } else if (lower === 's') {
          event.preventDefault();
          this.toggleBookmark();
        }
      } else if (this.currentView === 'exam' && this.examState.active && !this.examState.submitted) {
        const q = this.examState.questions[this.examState.currentIndex];
        if (optionIdx !== -1 && q && optionIdx < q.options.length) {
          event.preventDefault();
          this.selectExamAnswer(optionIdx);
        } else if (key === 'ArrowRight') {
          event.preventDefault();
          this.examNext();
        } else if (key === 'ArrowLeft') {
          event.preventDefault();
          this.examPrev();
        }
      } else if (this.currentView === 'mistakes' && this.mistakesQuiz.active) {
        if (optionIdx !== -1 && !this.mistakesQuiz.answered && optionIdx < this.mistakesQuiz.options.length) {
          event.preventDefault();
          this.answerMistakeQuiz(optionIdx);
        } else if (key === 'ArrowRight' || (key === 'Enter' && this.mistakesQuiz.answered)) {
          event.preventDefault();
          this.nextMistakeQuiz();
        }
      }
    }

    /* -------------------------------------------------------------
       Practice View (Allena)
       ------------------------------------------------------------- */
    buildDiscrepancyHtml(q) {
      if (!this.hasDiscrepancyNote(q)) return '';
      const d = q.discrepancy_info;
      return `
        <div class="discrepancy-box">
          <div class="discrepancy-title">${escapeHtml(d.title || 'Nota sugli appunti')}</div>
          <div class="discrepancy-grid">
            <div class="discrepancy-cell marked">
              <span class="discrepancy-label">Negli appunti</span>
              ${escapeHtml(d.marked_answer)}
            </div>
            <div class="discrepancy-cell verified">
              <span class="discrepancy-label">Corretta</span>
              ${escapeHtml(d.expert_answer)}
            </div>
          </div>
          ${d.explanation ? `<div class="feedback-note">${escapeHtml(d.explanation)}</div>` : ''}
        </div>
      `;
    }

    updateSessionProgress() {
      const total = this.filteredQuestions.length;
      const pct = total > 0 ? ((this.currentIndex + 1) / total) * 100 : 0;
      const fill = document.getElementById('practice-progress-fill');
      if (fill) fill.style.width = `${pct}%`;

      const statsEl = document.getElementById('session-stats');
      if (statsEl) {
        statsEl.textContent = this.sessionAnswered > 0
          ? `${this.sessionCorrect}/${this.sessionAnswered} corrette`
          : '';
      }
    }

    renderPracticeCard() {
      const q = this.filteredQuestions[this.currentIndex];
      const counterEl = document.getElementById('card-counter');
      const topicEl = document.getElementById('card-topic-tag');
      const noteBadge = document.getElementById('card-note-badge');
      const questionEl = document.getElementById('card-question-text');
      const optionsEl = document.getElementById('card-options-container');
      const feedbackEl = document.getElementById('card-feedback-box');
      const bookmarkBtn = document.getElementById('btn-bookmark');
      const prevBtn = document.getElementById('btn-prev-q');
      const nextBtn = document.getElementById('btn-next-q');

      this.practiceAnswered = false;
      feedbackEl.className = 'feedback-box';
      feedbackEl.innerHTML = '';

      if (!q) {
        counterEl.textContent = '0 / 0';
        topicEl.textContent = '';
        noteBadge.style.display = 'none';
        questionEl.textContent = this.rawDatabase.length === 0
          ? 'Nessuna domanda caricata per questa materia.'
          : 'Nessuna domanda trovata con i filtri attuali.';
        optionsEl.innerHTML = '';
        bookmarkBtn.textContent = 'Salva';
        bookmarkBtn.classList.remove('active');
        prevBtn.disabled = true;
        nextBtn.disabled = true;
        this.updateSessionProgress();
        return;
      }

      counterEl.textContent = `${this.currentIndex + 1} / ${this.filteredQuestions.length}`;
      topicEl.textContent = q.topic || '';
      noteBadge.style.display = this.hasDiscrepancyNote(q) ? 'inline-flex' : 'none';
      questionEl.textContent = q.question;

      const isSaved = Boolean(this.bookmarks[this.getQuestionKey(q)]);
      bookmarkBtn.textContent = isSaved ? 'Salvata' : 'Salva';
      bookmarkBtn.classList.toggle('active', isSaved);

      prevBtn.disabled = this.currentIndex === 0;
      nextBtn.disabled = this.currentIndex >= this.filteredQuestions.length - 1;
      this.updateSessionProgress();

      const rawOpts = Array.isArray(q.options) ? q.options : [];
      if (rawOpts.length <= 1) {
        this.shuffledOptions = [];
        optionsEl.innerHTML = `
          <div class="direct-answer-box">
            <button type="button" class="btn btn-primary" onclick="window.app.revealDirectAnswer()">Mostra risposta</button>
          </div>
        `;
        return;
      }

      this.shuffledOptions = shuffleArray(
        rawOpts.map(opt => ({
          text: opt,
          isCorrect: opt === q.correct_answer
        }))
      );

      optionsEl.innerHTML = this.shuffledOptions
        .map((opt, idx) => `
          <button type="button" class="option-btn" id="opt-btn-${idx}" onclick="window.app.handleOptionClick(${idx})">
            <span class="option-key">${LETTERS[idx] || idx + 1}</span>
            <span class="option-text">${escapeHtml(opt.text)}</span>
          </button>
        `)
        .join('');
    }

    handleOptionClick(clickedIdx) {
      if (this.practiceAnswered) return;
      const q = this.filteredQuestions[this.currentIndex];
      const selected = this.shuffledOptions[clickedIdx];
      if (!q || !selected) return;

      this.practiceAnswered = true;
      this.sessionAnswered++;

      document.querySelectorAll('#card-options-container .option-btn').forEach(btn => {
        btn.disabled = true;
      });

      const correctIdx = this.shuffledOptions.findIndex(o => o.isCorrect);
      const feedbackEl = document.getElementById('card-feedback-box');
      const noteText = q.verification_rationale || q.explanation || '';
      const discHtml = this.buildDiscrepancyHtml(q);

      if (selected.isCorrect) {
        this.sessionCorrect++;
        document.getElementById(`opt-btn-${clickedIdx}`).classList.add('correct');
        feedbackEl.className = 'feedback-box show correct';
        feedbackEl.innerHTML = `
          <div class="feedback-title">Corretta</div>
          ${noteText ? `<div class="feedback-text">${escapeHtml(noteText)}</div>` : ''}
          ${discHtml}
        `;
        this.removeMistake(this.getQuestionKey(q));
        this.removeMistake(q.id || q.uid);
      } else {
        document.getElementById(`opt-btn-${clickedIdx}`).classList.add('wrong');
        if (correctIdx !== -1) {
          document.getElementById(`opt-btn-${correctIdx}`).classList.add('correct');
        }
        feedbackEl.className = 'feedback-box show wrong';
        feedbackEl.innerHTML = `
          <div class="feedback-title">Errata</div>
          <div class="feedback-text">Risposta corretta: <strong>${escapeHtml(q.correct_answer)}</strong></div>
          ${noteText ? `<div class="feedback-note">${escapeHtml(noteText)}</div>` : ''}
          ${discHtml}
        `;
        this.addMistake(q);
      }

      this.updateSessionProgress();
    }

    revealDirectAnswer() {
      const q = this.filteredQuestions[this.currentIndex];
      if (!q) return;
      this.practiceAnswered = true;
      const feedbackEl = document.getElementById('card-feedback-box');
      const noteText = q.verification_rationale || q.explanation || '';
      feedbackEl.className = 'feedback-box show correct';
      feedbackEl.innerHTML = `
        <div class="feedback-title">Risposta</div>
        <div class="feedback-text">${escapeHtml(q.correct_answer || '')}</div>
        ${noteText ? `<div class="feedback-note">${escapeHtml(noteText)}</div>` : ''}
        ${this.buildDiscrepancyHtml(q)}
      `;
    }

    nextQuestion() {
      if (this.currentIndex < this.filteredQuestions.length - 1) {
        this.currentIndex++;
        this.renderPracticeCard();
      }
    }

    prevQuestion() {
      if (this.currentIndex > 0) {
        this.currentIndex--;
        this.renderPracticeCard();
      }
    }

    shuffleQuestions() {
      this.filteredQuestions = shuffleArray(this.filteredQuestions);
      this.currentIndex = 0;
      this.renderPracticeCard();
    }

    /* -------------------------------------------------------------
       Bookmarks
       ------------------------------------------------------------- */
    getBookmarksStorageKey(subjectId) {
      return `iulm_quiz_bookmarks_${subjectId}`;
    }

    loadBookmarks(subjectId) {
      try {
        return JSON.parse(localStorage.getItem(this.getBookmarksStorageKey(subjectId)) || '{}');
      } catch (_e) {
        return {};
      }
    }

    saveBookmarks() {
      if (!this.currentSubject) return;
      localStorage.setItem(
        this.getBookmarksStorageKey(this.currentSubject.id),
        JSON.stringify(this.bookmarks)
      );
    }

    toggleBookmark() {
      const q = this.filteredQuestions[this.currentIndex];
      if (!q) return;
      const key = this.getQuestionKey(q);
      if (this.bookmarks[key]) {
        delete this.bookmarks[key];
      } else {
        this.bookmarks[key] = Date.now();
      }
      this.saveBookmarks();

      const btn = document.getElementById('btn-bookmark');
      if (btn) {
        const isSaved = Boolean(this.bookmarks[key]);
        btn.textContent = isSaved ? 'Salvata' : 'Salva';
        btn.classList.toggle('active', isSaved);
      }
      this.buildFilterPills();
    }

    /* -------------------------------------------------------------
       Exam Simulation
       ------------------------------------------------------------- */
    updateExamStartSummary() {
      const pool = this.getLanguagePool().filter(
        q => Array.isArray(q.options) && q.options.length >= 2 && q.correct_answer
      );
      const cfg = (this.currentSubject && this.currentSubject.exam) || {};
      const count = Math.min(cfg.questionCount || 30, pool.length);
      const minutes = cfg.durationMinutes || 30;
      const pass = Math.min(cfg.passScore || 18, count || 18);

      const titleEl = document.getElementById('exam-start-title');
      const metaEl = document.getElementById('exam-start-meta');
      const startBtn = document.getElementById('btn-start-exam');

      if (titleEl) {
        titleEl.textContent = this.currentSubject
          ? `Simulazione ${this.currentSubject.shortName || this.currentSubject.name}`
          : 'Simulazione d\'esame';
      }
      if (pool.length === 0) {
        if (metaEl) metaEl.textContent = 'Servono domande a scelta multipla per avviare la simulazione.';
        if (startBtn) startBtn.disabled = true;
      } else {
        if (metaEl) metaEl.textContent = `${count} domande · ${minutes} minuti · soglia ${pass}`;
        if (startBtn) startBtn.disabled = false;
      }
    }

    renderExamViewState() {
      const startCard = document.getElementById('exam-start-card');
      const activeWrap = document.getElementById('exam-active-wrap');
      const resultsCard = document.getElementById('exam-results-card');

      if (this.examState.submitted) {
        startCard.style.display = 'none';
        activeWrap.style.display = 'none';
        resultsCard.style.display = 'block';
      } else if (this.examState.active) {
        startCard.style.display = 'none';
        activeWrap.style.display = 'flex';
        resultsCard.style.display = 'none';
        this.renderExamQuestion();
      } else {
        this.updateExamStartSummary();
        startCard.style.display = 'block';
        activeWrap.style.display = 'none';
        resultsCard.style.display = 'none';
      }
    }

    startNewExam() {
      const pool = this.getLanguagePool().filter(
        q => Array.isArray(q.options) && q.options.length >= 2 && q.correct_answer
      );
      if (pool.length === 0) {
        this.renderExamViewState();
        return;
      }

      if (this.examState.timerInterval) {
        clearInterval(this.examState.timerInterval);
      }

      const cfg = (this.currentSubject && this.currentSubject.exam) || {};
      const actualCount = Math.min(cfg.questionCount || 30, pool.length);
      const durationMinutes = cfg.durationMinutes || 30;
      const passScore = Math.min(cfg.passScore || Math.ceil(actualCount * 0.6), actualCount);

      const selected = shuffleArray(pool).slice(0, actualCount).map(q => ({
        ...q,
        options: shuffleArray(q.options)
      }));

      this.examState = {
        active: true,
        submitted: false,
        questions: selected,
        answers: {},
        currentIndex: 0,
        questionCount: actualCount,
        durationMinutes,
        passScore,
        timeLeft: durationMinutes * 60,
        timerInterval: null
      };

      document.getElementById('exam-confirm-banner').style.display = 'none';
      document.getElementById('exam-timer-display').classList.remove('urgent');
      document.getElementById('timer-val').textContent = `${String(durationMinutes).padStart(2, '0')}:00`;

      this.buildExamNav();
      this.startExamTimer();
      this.renderExamViewState();
    }

    startExamTimer() {
      if (this.examState.timerInterval) clearInterval(this.examState.timerInterval);
      const timerEl = document.getElementById('timer-val');
      const timerWrap = document.getElementById('exam-timer-display');

      this.examState.timerInterval = setInterval(() => {
        if (this.examState.timeLeft <= 0) {
          clearInterval(this.examState.timerInterval);
          this.submitExam(true);
          return;
        }
        this.examState.timeLeft--;
        const mins = Math.floor(this.examState.timeLeft / 60);
        const secs = this.examState.timeLeft % 60;
        timerEl.textContent = `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
        if (this.examState.timeLeft < 300) {
          timerWrap.classList.add('urgent');
        }
      }, 1000);
    }

    buildExamNav() {
      const grid = document.getElementById('exam-nav-grid');
      grid.innerHTML = this.examState.questions
        .map((_, i) => `<button type="button" class="nav-num-btn" id="exam-nav-btn-${i}" onclick="window.app.jumpToExamQuestion(${i})">${i + 1}</button>`)
        .join('');
    }

    jumpToExamQuestion(index) {
      this.examState.currentIndex = index;
      this.renderExamQuestion();
    }

    renderExamQuestion() {
      const idx = this.examState.currentIndex;
      const total = this.examState.questions.length;
      const q = this.examState.questions[idx];
      if (!q) return;

      const answeredCount = Object.keys(this.examState.answers).length;
      document.getElementById('exam-progress-text').textContent = `${answeredCount} / ${total} risposte`;

      document.querySelectorAll('.nav-num-btn').forEach((btn, i) => {
        btn.classList.toggle('current', i === idx);
        btn.classList.toggle('answered', this.examState.answers[i] !== undefined);
      });

      document.getElementById('exam-card-topic-tag').textContent = q.topic || '';
      document.getElementById('exam-card-counter').textContent = `${idx + 1} / ${total}`;
      document.getElementById('exam-question-text').textContent = q.question;

      document.getElementById('btn-exam-prev').disabled = idx === 0;
      document.getElementById('btn-exam-next').disabled = idx >= total - 1;

      const container = document.getElementById('exam-options-container');
      container.innerHTML = q.options
        .map((opt, optIdx) => {
          const isSelected = this.examState.answers[idx] === optIdx;
          return `
            <button type="button" class="option-btn ${isSelected ? 'selected' : ''}" onclick="window.app.selectExamAnswer(${optIdx})">
              <span class="option-key">${LETTERS[optIdx] || optIdx + 1}</span>
              <span class="option-text">${escapeHtml(opt)}</span>
            </button>
          `;
        })
        .join('');
    }

    selectExamAnswer(optIdx) {
      if (this.examState.submitted) return;
      this.examState.answers[this.examState.currentIndex] = optIdx;
      this.renderExamQuestion();
    }

    examNext() {
      if (this.examState.currentIndex < this.examState.questions.length - 1) {
        this.examState.currentIndex++;
        this.renderExamQuestion();
      }
    }

    examPrev() {
      if (this.examState.currentIndex > 0) {
        this.examState.currentIndex--;
        this.renderExamQuestion();
      }
    }

    dismissExamConfirm() {
      document.getElementById('exam-confirm-banner').style.display = 'none';
    }

    submitExam(force = false) {
      const total = this.examState.questions.length;
      if (total === 0) return;

      if (!force) {
        const answeredCount = Object.keys(this.examState.answers).length;
        if (answeredCount < total) {
          document.getElementById('unanswered-count-text').textContent = String(total - answeredCount);
          document.getElementById('exam-confirm-banner').style.display = 'flex';
          return;
        }
      }

      document.getElementById('exam-confirm-banner').style.display = 'none';
      clearInterval(this.examState.timerInterval);
      this.examState.timerInterval = null;
      this.examState.submitted = true;
      this.examState.active = false;

      let correctCount = 0;
      let wrongCount = 0;

      this.examState.questions.forEach((q, i) => {
        const chosenIdx = this.examState.answers[i];
        if (chosenIdx !== undefined && q.options[chosenIdx] === q.correct_answer) {
          correctCount++;
        } else {
          wrongCount++;
          this.addMistake(q);
        }
      });

      const pct = Math.round((correctCount / total) * 100);
      document.getElementById('exam-final-score').textContent = `${correctCount} / ${total}`;
      document.getElementById('exam-status-text').textContent =
        correctCount >= this.examState.passScore ? 'Superato' : 'Non superato';
      document.getElementById('stat-correct-count').textContent = String(correctCount);
      document.getElementById('stat-wrong-count').textContent = String(wrongCount);
      document.getElementById('stat-accuracy-pct').textContent = `${pct}%`;

      this.examReviewFilter = wrongCount > 0 ? 'wrong' : 'all';
      this.renderExamReview();
      this.renderExamViewState();
    }

    setExamReviewFilter(mode) {
      this.examReviewFilter = mode;
      this.renderExamReview();
    }

    renderExamReview() {
      const wrongBtn = document.getElementById('btn-review-wrong');
      const allBtn = document.getElementById('btn-review-all');
      if (wrongBtn) wrongBtn.classList.toggle('active', this.examReviewFilter === 'wrong');
      if (allBtn) allBtn.classList.toggle('active', this.examReviewFilter === 'all');

      const listEl = document.getElementById('exam-review-list');
      const items = this.examState.questions
        .map((q, i) => {
          const chosenIdx = this.examState.answers[i];
          const chosen = chosenIdx !== undefined ? q.options[chosenIdx] : null;
          const isCorrect = chosen === q.correct_answer;
          return { index: i + 1, q, chosen, isCorrect };
        })
        .filter(item => this.examReviewFilter === 'all' || !item.isCorrect);

      if (items.length === 0) {
        listEl.innerHTML = '<div class="card empty-state">Nessun errore in questa simulazione.</div>';
        return;
      }

      listEl.innerHTML = items
        .map(item => `
          <div class="list-card ${item.isCorrect ? 'is-correct' : 'is-wrong'}">
            <div class="list-card-head">
              <span class="card-label">${item.index}. ${escapeHtml(item.q.topic || '')}</span>
            </div>
            <div class="list-card-q">${escapeHtml(item.q.question)}</div>
            ${!item.isCorrect ? `<div class="list-card-wrong">Tua risposta: ${escapeHtml(item.chosen || 'Nessuna risposta')}</div>` : ''}
            <div class="list-card-a">Corretta: <strong>${escapeHtml(item.q.correct_answer)}</strong></div>
          </div>
        `)
        .join('');
    }

    reviewExamErrors() {
      this.switchView('mistakes');
    }

    /* -------------------------------------------------------------
       Mistakes (Errori) — List + Interactive Quiz
       ------------------------------------------------------------- */
    getMistakesStorageKey(subjectId) {
      return `iulm_quiz_mistakes_${subjectId}`;
    }

    loadMistakes(subjectId) {
      const storageKey = this.getMistakesStorageKey(subjectId);
      try {
        const existing = localStorage.getItem(storageKey);
        if (existing) return JSON.parse(existing);
        if (subjectId === 'neuromarketing') {
          const legacy = localStorage.getItem('nm_mistakes_v2');
          if (legacy) {
            localStorage.setItem(storageKey, legacy);
            return JSON.parse(legacy);
          }
        }
        return {};
      } catch (_e) {
        return {};
      }
    }

    saveMistakes() {
      if (!this.currentSubject) return;
      localStorage.setItem(
        this.getMistakesStorageKey(this.currentSubject.id),
        JSON.stringify(this.mistakes)
      );
      this.updateMistakesBadge();
    }

    addMistake(q) {
      const id = q.id || q.uid || (q.question || '').substring(0, 40);
      this.mistakes[id] = {
        question: q.question,
        options: q.options,
        correct_answer: q.correct_answer,
        topic: q.topic,
        timestamp: Date.now()
      };
      this.saveMistakes();
    }

    removeMistake(id) {
      if (id && this.mistakes[id]) {
        delete this.mistakes[id];
        this.saveMistakes();
      }
    }

    removeMistakeByIndex(idx) {
      const keys = Object.keys(this.mistakes);
      if (keys[idx] !== undefined) {
        this.removeMistake(keys[idx]);
        this.renderMistakesView();
      }
    }

    updateMistakesBadge() {
      const count = Object.keys(this.mistakes).length;
      const badge = document.getElementById('mistakes-count-badge');
      if (!badge) return;
      badge.textContent = String(count);
      badge.style.display = count > 0 ? 'inline-flex' : 'none';
    }

    renderMistakesView() {
      const emptyBox = document.getElementById('no-mistakes-box');
      const listWrap = document.getElementById('mistakes-list-wrap');
      const quizWrap = document.getElementById('mistakes-quiz-wrap');

      if (this.mistakesQuiz.active) {
        emptyBox.style.display = 'none';
        listWrap.style.display = 'none';
        quizWrap.style.display = 'flex';
        this.renderMistakeQuizCard();
        return;
      }

      const entries = Object.entries(this.mistakes);
      quizWrap.style.display = 'none';

      if (entries.length === 0) {
        emptyBox.style.display = 'block';
        listWrap.style.display = 'none';
        return;
      }

      emptyBox.style.display = 'none';
      listWrap.style.display = 'flex';

      const heading = document.getElementById('mistakes-heading');
      heading.textContent = entries.length === 1
        ? '1 errore da ripassare'
        : `${entries.length} errori da ripassare`;

      const startQuizBtn = document.getElementById('btn-start-mistakes-quiz');
      const hasMulti = entries.some(([, m]) => Array.isArray(m.options) && m.options.length >= 2);
      startQuizBtn.style.display = hasMulti ? 'inline-flex' : 'none';

      document.getElementById('mistakes-items-list').innerHTML = entries
        .map(([, m], idx) => `
          <div class="list-card">
            <div class="list-card-head">
              <span class="card-label">${escapeHtml(m.topic || '')}</span>
              <button type="button" class="btn btn-ghost btn-sm" onclick="window.app.removeMistakeByIndex(${idx})">Rimuovi</button>
            </div>
            <div class="list-card-q">${escapeHtml(m.question)}</div>
            <div class="list-card-a"><strong>${escapeHtml(m.correct_answer)}</strong></div>
          </div>
        `)
        .join('');
    }

    startMistakesQuiz() {
      const queue = shuffleArray(
        Object.entries(this.mistakes)
          .filter(([, m]) => Array.isArray(m.options) && m.options.length >= 2 && m.correct_answer)
          .map(([key, m]) => ({ key, ...m }))
      );
      if (queue.length === 0) return;

      this.mistakesQuiz = {
        active: true,
        queue,
        index: 0,
        options: [],
        answered: false
      };
      this.renderMistakesView();
    }

    stopMistakesQuiz() {
      this.mistakesQuiz.active = false;
      this.renderMistakesView();
    }

    renderMistakeQuizCard() {
      const item = this.mistakesQuiz.queue[this.mistakesQuiz.index];
      if (!item) {
        this.stopMistakesQuiz();
        return;
      }

      this.mistakesQuiz.answered = false;
      this.mistakesQuiz.options = shuffleArray(
        item.options.map(opt => ({
          text: opt,
          isCorrect: opt === item.correct_answer
        }))
      );

      document.getElementById('mistakes-quiz-counter').textContent =
        `${this.mistakesQuiz.index + 1} / ${this.mistakesQuiz.queue.length}`;
      document.getElementById('mq-topic').textContent = item.topic || '';
      document.getElementById('mq-question').textContent = item.question;

      const feedbackEl = document.getElementById('mq-feedback');
      feedbackEl.className = 'feedback-box';
      feedbackEl.innerHTML = '';

      const nextBtn = document.getElementById('btn-mq-next');
      nextBtn.textContent = this.mistakesQuiz.index < this.mistakesQuiz.queue.length - 1
        ? 'Successiva →'
        : 'Fine';

      document.getElementById('mq-options').innerHTML = this.mistakesQuiz.options
        .map((opt, idx) => `
          <button type="button" class="option-btn" id="mq-opt-${idx}" onclick="window.app.answerMistakeQuiz(${idx})">
            <span class="option-key">${LETTERS[idx] || idx + 1}</span>
            <span class="option-text">${escapeHtml(opt.text)}</span>
          </button>
        `)
        .join('');
    }

    answerMistakeQuiz(clickedIdx) {
      if (this.mistakesQuiz.answered) return;
      const item = this.mistakesQuiz.queue[this.mistakesQuiz.index];
      const selected = this.mistakesQuiz.options[clickedIdx];
      if (!item || !selected) return;

      this.mistakesQuiz.answered = true;
      document.querySelectorAll('#mq-options .option-btn').forEach(btn => {
        btn.disabled = true;
      });

      const correctIdx = this.mistakesQuiz.options.findIndex(o => o.isCorrect);
      const feedbackEl = document.getElementById('mq-feedback');

      if (selected.isCorrect) {
        document.getElementById(`mq-opt-${clickedIdx}`).classList.add('correct');
        feedbackEl.className = 'feedback-box show correct';
        feedbackEl.innerHTML = '<div class="feedback-title">Corretta — rimossa dagli errori</div>';
        this.removeMistake(item.key);
      } else {
        document.getElementById(`mq-opt-${clickedIdx}`).classList.add('wrong');
        if (correctIdx !== -1) {
          document.getElementById(`mq-opt-${correctIdx}`).classList.add('correct');
        }
        feedbackEl.className = 'feedback-box show wrong';
        feedbackEl.innerHTML = `
          <div class="feedback-title">Errata</div>
          <div class="feedback-text">Risposta corretta: <strong>${escapeHtml(item.correct_answer)}</strong></div>
        `;
      }
    }

    nextMistakeQuiz() {
      if (this.mistakesQuiz.index < this.mistakesQuiz.queue.length - 1) {
        this.mistakesQuiz.index++;
        this.renderMistakeQuizCard();
      } else {
        this.stopMistakesQuiz();
      }
    }

    clearAllMistakes() {
      if (confirm('Svuotare gli errori salvati per questa materia?')) {
        this.mistakes = {};
        this.saveMistakes();
        this.renderMistakesView();
      }
    }

    /* -------------------------------------------------------------
       Archive
       ------------------------------------------------------------- */
    renderArchiveList() {
      const list = this.filteredQuestions;
      document.getElementById('archive-count').textContent = String(list.length);

      const container = document.getElementById('archive-items-list');
      const moreBtn = document.getElementById('btn-archive-more');

      if (list.length === 0) {
        container.innerHTML = '<div class="card empty-state">Nessuna domanda trovata.</div>';
        moreBtn.style.display = 'none';
        return;
      }

      const slice = list.slice(0, this.archiveLimit);
      container.innerHTML = slice
        .map((item, idx) => `
          <div class="list-card">
            <div class="list-card-head">
              <span class="card-label">${idx + 1}. ${escapeHtml(item.topic || '')}</span>
              ${this.hasDiscrepancyNote(item) ? '<span class="note-pill">Nota appunti</span>' : ''}
            </div>
            <div class="list-card-q">${escapeHtml(item.question)}</div>
            <div class="list-card-a"><strong>${escapeHtml(item.correct_answer || '—')}</strong></div>
            ${this.buildDiscrepancyHtml(item)}
            ${Array.isArray(item.options) && item.options.length > 1 ? `
              <div class="list-card-options">${item.options.map(escapeHtml).join(' · ')}</div>
            ` : ''}
          </div>
        `)
        .join('');

      const remaining = list.length - slice.length;
      if (remaining > 0) {
        moreBtn.style.display = 'inline-flex';
        moreBtn.textContent = `Mostra altre ${Math.min(ARCHIVE_PAGE_SIZE, remaining)}`;
      } else {
        moreBtn.style.display = 'none';
      }
    }

    loadMoreArchive() {
      this.archiveLimit += ARCHIVE_PAGE_SIZE;
      this.renderArchiveList();
    }
  }

  document.addEventListener('DOMContentLoaded', () => {
    window.app = new QuizApp();
    if ('serviceWorker' in navigator && (location.protocol === 'https:' || location.hostname === 'localhost')) {
      window.addEventListener('load', () => {
        navigator.serviceWorker.register('./sw.js').catch(() => {});
      });
    }
  });
})();
