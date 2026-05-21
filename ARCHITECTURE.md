# Intelligent Debugging System - Architecture Documentation

## Table of Contents
1. [System Overview](#system-overview)
2. [Architecture Diagram](#architecture-diagram)
3. [Technology Stack](#technology-stack)
4. [Frontend Architecture](#frontend-architecture)
5. [Backend Architecture](#backend-architecture)
6. [Multi-Agent System](#multi-agent-system)
7. [Data Layer](#data-layer)
8. [API Endpoints](#api-endpoints)
9. [Data Flow](#data-flow)
10. [Deployment](#deployment)

---

## System Overview

The Intelligent Debugging System is a multi-agent system designed for automated log and code analysis. It combines static code analysis, semantic search, and LLM-powered reasoning to identify bugs, suggest fixes, and generate comprehensive reports.

### Key Features
- **6-Agent Pipeline**: Sequential workflow for comprehensive debugging
- **Semantic Code Search**: ChromaDB vector store for intelligent code retrieval
- **Auto-Fix**: Template-based automated code fixes
- **Risk Analysis**: Security and quality scoring
- **Real-time Updates**: WebSocket-based progress tracking
- **Modern UI**: React-based dashboard with code editor
- **Flexible LLM**: Supports Google Gemini, Ollama, or rule-based fallback

---

## Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                              FRONTEND LAYER                                      │
│                         React 18 + Vite (Port 5173)                             │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                   │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐        │
│  │  Projects    │  │  Dashboard   │  │ Code Editor  │  │   Report     │        │
│  │    Page      │  │     Page     │  │     Page     │  │    Page      │        │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘        │
│         │                 │                  │                 │                 │
│         └─────────────────┴──────────────────┴─────────────────┘                 │
│                                    │                                             │
│                          ┌─────────▼──────────┐                                 │
│                          │   API Client       │                                 │
│                          │  (React Query)     │                                 │
│                          └─────────┬──────────┘                                 │
│                                    │                                             │
│                          ┌─────────▼──────────┐                                 │
│                          │  WebSocket Client  │                                 │
│                          └─────────┬──────────┘                                 │
│                                    │                                             │
└────────────────────────────────────┼─────────────────────────────────────────────┘
                                     │
                          HTTP/REST  │  WebSocket
                                     │
┌────────────────────────────────────▼─────────────────────────────────────────────┐
│                              BACKEND LAYER                                        │
│                        FastAPI + Python (Port 8001)                              │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                   │
│  ┌───────────────────────────────────────────────────────────────────────────┐  │
│  │                    LANGGRAPH MULTI-AGENT PIPELINE                          │  │
│  │                         (Sequential Workflow)                              │  │
│  ├───────────────────────────────────────────────────────────────────────────┤  │
│  │                                                                             │  │
│  │  START → Log Analysis → Error Localization → Code Retrieval →             │  │
│  │          Root Cause Analysis → Fix Suggestion → Bug Report → END          │  │
│  │                                                                             │  │
│  │  LLM Priority: Google Gemini → Ollama (gemma3) → Rule-Based               │  │
│  └───────────────────────────────────────────────────────────────────────────┘  │
│                                                                                   │
│  ┌─────────────────────────── CORE SERVICES ──────────────────────────────┐    │
│  │  • code_analyzer  • code_fixer  • risk_analyzer  • log_parser          │    │
│  │  • repo_processor • git_service • vector_store   • embedding_service   │    │
│  └──────────────────────────────────────────────────────────────────────────┘    │
│                                                                                   │
└───────────────────────────────┬───────────────────────────────────────────────────┘
                                │
                    ┌───────────┴───────────┐
                    │                       │
                    ▼                       ▼
        ┌────────────────────┐  ┌────────────────────┐
        │   SQLite Database  │  │   ChromaDB Vector  │
        │   (projects.db)    │  │   Store (chroma_db)│
        └────────────────────┘  └────────────────────┘
```

---

## AI Log Analyzer Chat Architecture

### Feature Overview
The AI Log Analyzer Chat is an interactive chat interface embedded in the Code Editor's AI Error Analysis sidebar, allowing users to paste error logs and receive instant AI-powered analysis without running a full project analysis.

### Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                         CODE EDITOR PAGE (CodeEditor.jsx)                        │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                   │
│  ┌──────────────────┐  ┌──────────────────────────────────────────────────┐    │
│  │   File Tree      │  │              Editor Area                          │    │
│  │   Sidebar        │  │   ┌──────────────────────────────────────┐       │    │
│  │                  │  │   │  Monaco Editor                        │       │    │
│  │  • Folders       │  │   │  • Syntax highlighting                │       │    │
│  │  • Files         │  │   │  • Line numbers                       │       │    │
│  │  • Navigation    │  │   │  • Error highlighting                 │       │    │
│  │                  │  │   └──────────────────────────────────────┘       │    │
│  └──────────────────┘  └──────────────────────────────────────────────────┘    │
│                                                                                   │
│  ┌─────────────────────────────────────────────────────────────────────────┐   │
│  │              AI ERROR ANALYSIS SIDEBAR (ErrorPanel)                      │   │
│  │                        Width: 320px (animated)                           │   │
│  ├─────────────────────────────────────────────────────────────────────────┤   │
│  │                                                                           │   │
│  │  ┌─────────────────────────────────────────────────────────────────┐   │   │
│  │  │  HEADER (Animated)                                               │   │   │
│  │  │  ┌──────┐  AI Log Analyzer              [Log Chat →]            │   │   │
│  │  │  │ 🐛   │  ● Ready                                               │   │   │
│  │  │  └──────┘                                                        │   │   │
│  │  └─────────────────────────────────────────────────────────────────┘   │   │
│  │                                                                           │   │
│  │  ┌─────────────────────────────────────────────────────────────────┐   │   │
│  │  │  VIEW SWITCHER (State: showChat)                                │   │   │
│  │  ├─────────────────────────────────────────────────────────────────┤   │   │
│  │  │                                                                   │   │   │
│  │  │  IF showChat === false:                                          │   │   │
│  │  │  ┌───────────────────────────────────────────────────────────┐  │   │   │
│  │  │  │  ANALYSIS REPORT VIEW                                      │  │   │   │
│  │  │  │  • AI Root Cause                                           │  │   │   │
│  │  │  │  • Error Type & Severity                                   │  │   │   │
│  │  │  │  │  • Suggested Fix                                         │  │   │   │
│  │  │  │  • Affected Files (clickable)                              │  │   │   │
│  │  │  │  • Risk Issues                                             │  │   │   │
│  │  │  │  • Confidence Score                                        │  │   │   │
│  │  │  └───────────────────────────────────────────────────────────┘  │   │   │
│  │  │                                                                   │   │   │
│  │  │  IF showChat === true:                                           │   │   │
│  │  │  ┌───────────────────────────────────────────────────────────┐  │   │   │
│  │  │  │  CHAT INTERFACE (Animated)                                 │  │   │   │
│  │  │  ├───────────────────────────────────────────────────────────┤  │   │   │
│  │  │  │  Chat Header                                               │  │   │   │
│  │  │  │  🐛 AI Log Analyzer  ● Ready          [← Back]            │  │   │   │
│  │  │  ├───────────────────────────────────────────────────────────┤  │   │   │
│  │  │  │  Messages Area (Scrollable)                                │  │   │   │
│  │  │  │                                                             │  │   │   │
│  │  │  │  ┌─────────────────────────────────────────────────────┐  │  │   │   │
│  │  │  │  │  Empty State (if no messages)                        │  │  │   │   │
│  │  │  │  │  • Animated bug icon with glow                       │  │  │   │   │
│  │  │  │  │  • "Paste your error logs below"                     │  │  │   │   │
│  │  │  │  │  • Feature badges (animated)                         │  │  │   │   │
│  │  │  │  └─────────────────────────────────────────────────────┘  │  │   │   │
│  │  │  │                                                             │  │   │   │
│  │  │  │  ┌─────────────────────────────────────────────────────┐  │  │   │   │
│  │  │  │  │  User Message (Right-aligned)                        │  │  │   │   │
│  │  │  │  │  👤  [Purple gradient bubble]                        │  │  │   │   │
│  │  │  │  │      "Hello"                                         │  │  │   │   │
│  │  │  │  └─────────────────────────────────────────────────────┘  │  │   │   │
│  │  │  │                                                             │  │   │   │
│  │  │  │  ┌─────────────────────────────────────────────────────┐  │  │   │   │
│  │  │  │  │  Bot Message (Left-aligned)                          │  │  │   │   │
│  │  │  │  │  🐛  [Dark gradient bubble]                          │  │  │   │   │
│  │  │  │  │      "Unknown error"                                 │  │  │   │   │
│  │  │  │  │                                                       │  │  │   │   │
│  │  │  │  │      ┌─────────────────────────────────────────┐    │  │  │   │   │
│  │  │  │  │      │  ERROR TYPE                              │    │  │  │   │   │
│  │  │  │  │      │  ⚠️  UnknownError                        │    │  │  │   │   │
│  │  │  │  │      └─────────────────────────────────────────┘    │  │  │   │   │
│  │  │  │  │                                                       │  │  │   │   │
│  │  │  │  │      ┌─────────────────────────────────────────┐    │  │  │   │   │
│  │  │  │  │      │  AFFECTED FILES                          │    │  │  │   │   │
│  │  │  │  │      │  📄 file.py:42  [Click to jump] →       │    │  │  │   │   │
│  │  │  │  │      └─────────────────────────────────────────┘    │  │  │   │   │
│  │  │  │  └─────────────────────────────────────────────────────┘  │  │   │   │
│  │  │  │                                                             │  │   │   │
│  │  │  │  ┌─────────────────────────────────────────────────────┐  │  │   │   │
│  │  │  │  │  Loading State (if analyzing)                        │  │  │   │   │
│  │  │  │  │  🐛  Analyzing ● ● ●  (animated dots)                │  │  │   │   │
│  │  │  │  └─────────────────────────────────────────────────────┘  │  │   │   │
│  │  │  │                                                             │  │   │   │
│  │  │  ├───────────────────────────────────────────────────────────┤  │   │   │
│  │  │  │  Input Area                                                │  │   │   │
│  │  │  │  ┌─────────────────────────────────────────────────────┐  │  │   │   │
│  │  │  │  │  Textarea (4 rows, monospace)                        │  │  │   │   │
│  │  │  │  │  "Paste error logs here..."                          │  │  │   │   │
│  │  │  │  │  [Character counter badge]                           │  │  │   │   │
│  │  │  │  └─────────────────────────────────────────────────────┘  │  │   │   │
│  │  │  │                                                             │  │   │   │
│  │  │  │  Ctrl+Enter to send  ● AI Powered    [📤 Analyze Log]    │  │   │   │
│  │  │  └───────────────────────────────────────────────────────────┘  │   │   │
│  │  └─────────────────────────────────────────────────────────────────┘   │   │
│  └─────────────────────────────────────────────────────────────────────────┘   │
│                                                                                   │
└───────────────────────────────────────────────────────────────────────────────────┘
                                        │
                                        │ HTTP POST
                                        ▼
┌─────────────────────────────────────────────────────────────────────────────────┐
│                              BACKEND API LAYER                                   │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                   │
│  POST /upload/parse-log-preview                                                  │
│  ├─ Input: FormData { logs_content: string }                                    │
│  ├─ Process: parse_logs(logs_content)                                           │
│  └─ Output: {                                                                    │
│       error_message: string,                                                     │
│       error_type: string,                                                        │
│       files: string[],                                                           │
│       line_numbers: number[],                                                    │
│       stack_trace: string,                                                       │
│       severity: string                                                           │
│     }                                                                             │
│                                                                                   │
│  ┌─────────────────────────────────────────────────────────────────────────┐   │
│  │  LOG PARSER SERVICE (log_parser.py)                                      │   │
│  ├─────────────────────────────────────────────────────────────────────────┤   │
│  │                                                                           │   │
│  │  1. Regex Pattern Matching                                               │   │
│  │     • Python: Traceback, File "...", line X                              │   │
│  │     • JavaScript: at functionName (file.js:line:col)                     │   │
│  │     • Java: at package.Class.method(File.java:line)                      │   │
│  │     • Generic: ERROR, FATAL, Exception patterns                          │   │
│  │                                                                           │   │
│  │  2. Error Type Detection                                                 │   │
│  │     • NullPointerError, TypeError, SyntaxError                           │   │
│  │     • DatabaseError, NetworkError, etc.                                  │   │
│  │                                                                           │   │
│  │  3. File Path Extraction                                                 │   │
│  │     • Normalize paths (/, \)                                             │   │
│  │     • Extract line numbers                                               │   │
│  │     • Build file-line pairs                                              │   │
│  │                                                                           │   │
│  │  4. Severity Classification                                              │   │
│  │     • CRITICAL: Fatal, Crash                                             │   │
│  │     • ERROR: Exception, Error                                            │   │
│  │     • WARNING: Warn, Deprecated                                          │   │
│  │                                                                           │   │
│  └─────────────────────────────────────────────────────────────────────────┘   │
│                                                                                   │
└─────────────────────────────────────────────────────────────────────────────────┘
```

### Component Hierarchy

```
CodeEditor (Main Component)
├── File Tree Sidebar
├── Monaco Editor Area
└── AI Error Analysis Sidebar (AnimatePresence)
    └── ErrorPanel Component
        ├── State Management
        │   ├── showChat (boolean)
        │   ├── logInput (string)
        │   ├── chatMessages (array)
        │   ├── isAnalyzing (boolean)
        │   └── chatEndRef (ref)
        │
        ├── Data Fetching
        │   ├── useQuery (comprehensive-report)
        │   └── uploadApi.parseLogPreview (mutation)
        │
        └── Conditional Rendering
            ├── IF showChat === false
            │   └── Analysis Report View
            │       ├── Header (animated)
            │       ├── AI Root Cause Section
            │       ├── Affected Files Section
            │       └── Risk Issues Section
            │
            └── IF showChat === true
                └── Chat Interface View
                    ├── Chat Header (animated)
                    ├── Messages Area
                    │   ├── Empty State (animated)
                    │   ├── User Messages (right)
                    │   ├── Bot Messages (left)
                    │   │   ├── Message Bubble
                    │   │   ├── Error Type Card
                    │   │   └── Files Card (clickable)
                    │   └── Loading State
                    └── Input Area
                        ├── Textarea (monospace)
                        ├── Character Counter
                        └── Analyze Button
```

### Data Flow Sequence

```
┌──────┐                    ┌──────────┐                    ┌─────────┐
│ User │                    │ Frontend │                    │ Backend │
└──┬───┘                    └────┬─────┘                    └────┬────┘
   │                             │                               │
   │ 1. Click "Log Chat"         │                               │
   ├────────────────────────────>│                               │
   │                             │                               │
   │                             │ 2. setState(showChat: true)   │
   │                             │    + Animate transition       │
   │                             │                               │
   │ 3. Paste error logs         │                               │
   ├────────────────────────────>│                               │
   │                             │                               │
   │ 4. Press Ctrl+Enter         │                               │
   ├────────────────────────────>│                               │
   │                             │                               │
   │                             │ 5. Add user message to state  │
   │                             │    + Animate message in       │
   │                             │                               │
   │                             │ 6. POST /upload/parse-log-preview
   │                             ├──────────────────────────────>│
   │                             │                               │
   │                             │                               │ 7. parse_logs()
   │                             │                               │    • Regex matching
   │                             │                               │    • Extract files
   │                             │                               │    • Detect error type
   │                             │                               │    • Classify severity
   │                             │                               │
   │                             │ 8. Return parsed data         │
   │                             │<──────────────────────────────┤
   │                             │                               │
   │                             │ 9. Add bot message to state   │
   │                             │    + Animate message in       │
   │                             │    + Render error cards       │
   │                             │                               │
   │ 10. View results            │                               │
   │<────────────────────────────┤                               │
   │                             │                               │
   │ 11. Click file path         │                               │
   ├────────────────────────────>│                               │
   │                             │                               │
   │                             │ 12. onJump(file, line)        │
   │                             │     • Find file in tree       │
   │                             │     • Load file content       │
   │                             │     • Scroll to line          │
   │                             │     • Highlight error         │
   │                             │                               │
   │ 13. File opened in editor   │                               │
   │<────────────────────────────┤                               │
   │                             │                               │
```

### Animation System

```
Framer Motion Animations:
├── Panel Transitions
│   ├── initial: { width: 0, opacity: 0 }
│   ├── animate: { width: 320, opacity: 1 }
│   └── exit: { width: 0, opacity: 0 }
│
├── Header Animations
│   ├── Bug Icon: rotate [0, 5, -5, 0] (3s loop)
│   ├── Status Dot: scale [1, 1.3, 1] (2s loop)
│   └── Arrow: x [0, 2, 0] (1.5s loop)
│
├── Empty State
│   ├── Bug Icon: y [0, -10, 0] (3s loop)
│   ├── Text: staggered fade-in (0.2s delays)
│   └── Badges: scale from 0.9 to 1 (0.6s delay)
│
├── Messages
│   ├── Entry: opacity 0→1, y 10→0, scale 0.95→1
│   ├── Stagger: 0.05s per message
│   ├── Avatar: scale 1.1 on hover
│   └── Bubble: scale 1.01 on hover
│
├── Error Cards
│   ├── Entry: opacity 0→1, height 0→auto
│   ├── Hover: scale 1.02
│   └── File Buttons: x 0→3 on hover
│
├── Loading State
│   ├── Bug Icon: rotate 360° (1s loop)
│   └── Dots: opacity [0.3, 1, 0.3] (1s loop, staggered)
│
└── Input Area
    ├── Focus: border-brand-500/50 + ring
    ├── Button: scale 1.05 on hover, 0.95 on tap
    └── Counter: scale from 0.8 to 1
```

### State Management

```javascript
// Local State (React hooks)
const [showChat, setShowChat] = useState(false)           // View toggle
const [logInput, setLogInput] = useState('')              // Textarea value
const [chatMessages, setChatMessages] = useState([])      // Message history
const [isAnalyzing, setIsAnalyzing] = useState(false)     // Loading state
const chatEndRef = useRef(null)                           // Auto-scroll

// Server State (React Query)
const { data: reportData, isLoading } = useQuery({
  queryKey: ['comprehensive-report', projectId],
  queryFn: () => comprehensiveApi.getReport(projectId)
})

// Message Structure
{
  role: 'user' | 'bot',
  content: string,
  data?: {
    error_type: string,
    files: string[],
    line_numbers: number[]
  },
  timestamp: number
}
```

### Key Features

1. **Instant Analysis** - No full pipeline required
2. **Real-time Feedback** - Animated loading states
3. **Clickable Results** - Jump directly to error locations
4. **Message History** - Persistent chat within session
5. **Keyboard Shortcuts** - Ctrl+Enter to analyze
6. **Responsive Design** - Smooth animations and transitions
7. **Error Handling** - Graceful fallbacks
8. **Auto-scroll** - Always show latest message

---

## Technology Stack

### Frontend
- **React** 18.x - UI library
- **Vite** 5.x - Build tool
- **TanStack Query** 5.x - Server state management
- **Tailwind CSS** 3.x - Styling
- **Framer Motion** 11.x - Animations
- **Monaco Editor** - Code editor
- **WebSocket API** - Real-time updates

### Backend
- **FastAPI** 0.104+ - Web framework
- **LangChain** 0.2.16+ - LLM orchestration
- **LangGraph** 0.2.0+ - Multi-agent workflows
- **Google GenAI** 1.0.0+ - Gemini API
- **ChromaDB** 0.5.0+ - Vector database
- **Sentence Transformers** 2.7+ - Embeddings
- **SQLite** - Metadata storage
- **GitPython** 3.1.40+ - Git operations

---

## Frontend Architecture

### Pages
1. **ProjectsPage** - List, create, upload projects
2. **Dashboard** - Main control center with stats and controls
3. **CodeEditor** - Monaco-based editor with file tree
4. **ReportPage** - Comprehensive analysis results
5. **AgentVisualization** - Pipeline monitoring

### State Management
- **Server State**: React Query (caching, mutations)
- **Local State**: React hooks (UI, forms)
- **Real-time**: WebSocket (agent updates)

---

## Backend Architecture

### Project Structure
```
backend/
├── app/
│   ├── main.py              # FastAPI app
│   ├── config.py            # Settings
│   ├── database.py          # SQLite operations
│   ├── schemas.py           # Pydantic models
│   ├── agents/              # 6 LangGraph agents
│   ├── graph/               # Workflow definition
│   ├── routes/              # 8 API route modules
│   ├── services/            # Business logic
│   └── utils/               # Utilities
├── uploads/                 # Project files
├── chroma_db/              # Vector store
└── projects.db             # SQLite database
```

### Configuration (.env)
```bash
GOOGLE_API_KEY=your_api_key_here
GEMINI_MODEL=gemini-2.5-flash
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=gemma3
EMBEDDING_MODEL=all-MiniLM-L6-v2
```

---

## Multi-Agent System

### 6-Agent Sequential Pipeline

#### 1. Log Analysis Agent (15%)
- **Input**: Raw logs
- **Process**: Parse errors, extract stack traces
- **Output**: Structured error data

#### 2. Error Localization Agent (30%)
- **Input**: Parsed logs
- **Process**: Identify affected files
- **Output**: File paths list

#### 3. Code Retrieval Agent (50%)
- **Input**: Error data, file paths
- **Process**: Semantic search in ChromaDB
- **Output**: Relevant code chunks

#### 4. Root Cause Analysis Agent (70%)
- **Input**: Logs + code chunks
- **Process**: LLM reasoning (Gemini → Ollama → Rules)
- **Output**: Root cause + confidence score

#### 5. Fix Suggestion Agent (85%)
- **Input**: Root cause + code context
- **Process**: Template-based fix generation
- **Output**: Code fix + explanation

#### 6. Bug Report Agent (100%)
- **Input**: All previous outputs
- **Process**: Compile comprehensive report
- **Output**: Final debugging report

### LLM Provider Priority
1. **Google Gemini** (Primary) - Fast, reliable, online
2. **Ollama** (Secondary) - Local, private, offline
3. **Rule-Based** (Fallback) - Always available

---

## Data Layer

### SQLite Database (projects.db)
- **projects** - Project metadata
- **risks** - Security/quality risks
- **analysis_reports** - Debugging reports
- **modifications** - Code changes
- **checkpoints** - Version snapshots

### ChromaDB Vector Store
- **Collections**: One per project (`project_{id}_code`)
- **Embeddings**: all-MiniLM-L6-v2 (384 dimensions)
- **Search**: Cosine similarity
- **Metadata**: file_path, start_line

---

## API Endpoints

### Projects
```
GET    /projects              → List all
POST   /projects              → Create
GET    /projects/{id}         → Get details
PUT    /projects/{id}         → Update
DELETE /projects/{id}         → Delete
GET    /projects/{id}/files   → File tree
POST   /projects/{id}/read-file  → Read file
POST   /projects/{id}/write-file → Write file
```

### Upload
```
POST   /upload/zip            → Upload ZIP
POST   /upload/logs/{id}      → Upload logs
POST   /git/clone             → Clone GitHub
```

### Analysis
```
POST   /comprehensive/projects/{id}/full-analysis → Run pipeline
POST   /comprehensive/projects/{id}/auto-fix → Apply fixes
GET    /comprehensive/projects/{id}/analysis-report → Get report
```

### WebSocket
```
WS     /ws/agent-stream/{id}  → Real-time updates
```

---

## Data Flow

### 1. Project Upload
```
User uploads ZIP/GitHub → Extract to uploads/ → Scan code → 
Chunk files → Generate embeddings → Index in ChromaDB
```

### 2. Analysis Pipeline
```
User triggers analysis → Open WebSocket → Run 6 agents → 
Each agent updates progress → Save results to DB → 
Broadcast completion → Frontend updates
```

### 3. Code Editing
```
User opens file → Read from disk → Display in Monaco → 
User edits → Save to disk → Re-index in ChromaDB
```

---

## Deployment

### Development
```bash
# Backend
cd backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8001

# Frontend
cd frontend
npm install
npm run dev
```

### Production
- **Docker Compose** for containerization
- **Nginx** as reverse proxy
- **SSL/TLS** for HTTPS
- **Environment variables** for secrets
- **Persistent volumes** for data

### Access
- Frontend: http://localhost:5173
- Backend: http://localhost:8001
- API Docs: http://localhost:8001/docs

---

## Key Metrics

- **Analysis Time**: 30-60 seconds per project
- **Accuracy**: 70-95% confidence scores
- **Supported Languages**: Python, JavaScript, TypeScript, Java, Go, etc.
- **Max Project Size**: 100MB (configurable)
- **Concurrent Users**: Scales with backend instances

---

## Security

- **Input Validation**: Pydantic schemas
- **File Upload**: Size limits, type checking
- **SQL Injection**: Parameterized queries
- **CORS**: Configurable origins
- **API Keys**: Environment variables
- **Code Execution**: Sandboxed (optional)

---

## Use Cases

1. **Bug Debugging** - Analyze logs and find root causes
2. **Code Review** - Identify security and quality issues
3. **Risk Assessment** - Score project risks
4. **Auto-Fix** - Apply automated code fixes
5. **Learning** - Understand error patterns

---

## Documentation

- **API Docs**: http://localhost:8001/docs (Swagger UI)
- **Architecture**: This file
- **Setup Guide**: README.md
- **Contributing**: CONTRIBUTING.md

---

## Contributing

1. Fork the repository
2. Create feature branch
3. Make changes
4. Write tests
5. Submit pull request

---

## License

MIT License - See LICENSE file for details

---

## Team

Maintained by the Development Team

---

**Last Updated**: 2026-03-09
**Version**: 1.0.0