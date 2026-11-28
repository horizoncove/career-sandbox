# -*- coding: utf-8 -*-
"""Career Sandbox UI strings — zh / en / ja / ko.

Default language is Chinese (zh). The dictionary is serialized into the
page as `const I18N=...` and applied in the browser from localStorage.
"""

from __future__ import annotations

import json

LANGS = (
    {"code": "zh", "nativeLabel": "中文"},
    {"code": "en", "nativeLabel": "English"},
    {"code": "ja", "nativeLabel": "日本語"},
    {"code": "ko", "nativeLabel": "한국어"},
)
DEFAULT = "zh"
STORAGE_KEY = "cs_lang"

# Brand names stay as written except WeChat in Chinese.
I18N = {
    "zh": {},
    "en": {},
    "ja": {},
    "ko": {},
}

# key: (zh, en, ja, ko)
_S = {
    # chrome
    "tagline": ("作品样本，不是关键词", "work samples, not keywords", "キーワードではなくワークサンプル", "키워드가 아니라 작업 샘플"),
    "workspace": ("工作台", "Workspace", "ワークスペース", "워크스페이스"),
    "sign_in": ("登录", "Sign in", "サインイン", "로그인"),
    "sign_out": ("退出", "Sign out", "サインアウト", "로그아웃"),
    "get_20": ("领取 20 额度", "Get 20 credits", "20 クレジットを受け取る", "크레딧 20개 받기"),
    "lang_group": ("界面语言", "Interface language", "表示言語", "인터페이스 언어"),
    # titles
    "title_landing": ("Career Sandbox — 用证据证明", "Career Sandbox — prove it with evidence", "Career Sandbox — 証拠で証明する", "Career Sandbox — 증거로 증명하다"),
    "title_login": ("登录 — Career Sandbox", "Sign in — Career Sandbox", "サインイン — Career Sandbox", "로그인 — Career Sandbox"),
    "title_register": ("创建账户 — Career Sandbox", "Create account — Career Sandbox", "アカウント作成 — Career Sandbox", "계정 만들기 — Career Sandbox"),
    "title_ws": ("工作台 — Career Sandbox", "Workspace — Career Sandbox", "ワークスペース — Career Sandbox", "워크스페이스 — Career Sandbox"),
    "title_signed_out": ("已退出", "Signed out", "サインアウトしました", "로그아웃됨"),
    "title_verify": ("已验证的作品样本 — Career Sandbox", "Verified work sample — Career Sandbox", "検証済みワークサンプル — Career Sandbox", "검증된 작업 샘플 — Career Sandbox"),
    "title_admin": ("管理", "Admin", "管理", "관리"),
    "title_codes": ("邀请码 — Career Sandbox", "Codes — Career Sandbox", "招待コード — Career Sandbox", "초대 코드 — Career Sandbox"),
    "title_404": ("未找到", "Not found", "見つかりません", "찾을 수 없음"),
    "title_error": ("出错了", "Error", "エラー", "오류"),
    # landing hero + intake
    "hero_h": (
        "证明你能<br>带着 <u>AI</u> 把活干成。",
        "Prove you can<br>ship <u>with AI</u>.",
        "証明せよ。<br><u>AI とともに</u>出荷できることを。",
        "증명하라.<br><u>AI와 함께</u>출시할 수 있음을.",
    ),
    "hero_p": (
        "简历是主张，作品样本才是证据。两侧文本贴上，我们画出其间的距离。然后你有三轮把它补上。",
        "A resume is a claim. A work sample is evidence. Paste both texts and we draw the distance between them — then you get three rounds to close it.",
        "履歴書は主張であり、ワークサンプルが証拠だ。両方のテキストを貼れば距離を描き、埋めるための三つのラウンドが始まる。",
        "이력서는 주장이고, 작업 샘플이 증거다. 양쪽 텍스트를 붙이면 거리를 그리고, 그 간극을 메울 세 라운드가 주어진다.",
    ),
    "label_resume": ("你的简历文本", "Your resume text", "履歴書のテキスト", "이력서 텍스트"),
    "ph_resume": ("贴上即可。在你保存档案之前，它只留在这个标签页里。", "Paste it. It stays in your tab until you save a profile.", "貼り付けてください。プロフィールを保存するまで、このタブの中だけに残ります。", "붙여 넣으세요. 프로필을 저장하기 전에는 이 탭 안에만 남습니다."),
    "label_jd": ("职位描述", "The job description", "求人票", "채용 공고"),
    "ph_jd": ("原文，不要摘要。", "The posting itself, not a summary of it.", "要約ではなく、求人票そのもの。", "요약이 아니라 공고 원문."),
    "draw_gap": ("画出差距", "Draw the gap", "ギャップを描く", "간극을 그리다"),
    "sample_pair": ("使用示例对照", "Use the sample pair", "サンプルの組を使う", "샘플 쌍 사용"),
    "hint_free": ("未登录每天可免费扫描一次", "one free scan per day without an account", "アカウントなしで1日1回無料診断", "계정 없이 하루 한 번 무료 진단"),
    "hint_sample": ("示例已载入 — 按「画出差距」", "sample pair loaded — press Draw the gap", "サンプルを読み込みました — 「ギャップを描く」を押してください", "샘플을 불러왔습니다 — 「간극을 그리다」를 누르세요"),
    "hint_need_both": ("两边都要有 — 差距是比较出来的。", "Both sides are needed — a gap is a comparison.", "両方必要です。ギャップは比較から生まれます。", "양쪽이 모두 필요합니다. 간극은 비교에서 나옵니다."),
    "scanning": ("正在阅读两侧文本…", "Reading both texts…", "両方のテキストを読んでいます…", "양쪽 텍스트를 읽는 중…"),
    "hint_free_used": ("这个浏览器今天已经用过免费扫描 — 登录可获得 20 额度。", "This browser already used its free scan today — sign in for 20 credits.", "このブラウザは本日の無料診断を使い切っています。サインインで 20 クレジット。", "이 브라우저는 오늘 무료 진단을 이미 사용했습니다. 로그인하면 크레딧 20개를 받습니다."),
    "hint_scan_fail": ("扫描失败：{msg}", "Scan failed: {msg}", "診断に失敗しました: {msg}", "진단 실패: {msg}"),
    "gaps_th": ("职位要求了、但你的句子里没有写出来的", "What the posting asks for and your lines do not show", "求人が求めているのに、あなたの文には出てこないこと", "공고가 요구하지만 당신의 문장에 나타나지 않는 것"),
    "weight": ("权重", "Weight", "重み", "가중치"),
    "w_high": ("高", "high", "高", "높음"),
    "w_mid": ("中", "mid", "中", "중간"),
    "w_low": ("低", "low", "低", "낮음"),
    "open_ws": ("打开工作台", "Open the workspace", "ワークスペースを開く", "워크스페이스 열기"),
    "rounds_trail": ("重写 · 高压轮 · 限时样本", "rewrite · pressure round · timed sample", "書き換え · 高圧ラウンド · 制限時間付きサンプル", "재작성 · 고압 라운드 · 시간 제한 샘플"),
    "how_h": ("三轮怎么进行。", "How the three rounds work.", "三つのラウンドの進め方。", "세 라운드가 돌아가는 방식."),
    "how_k": ("大约 65 分钟<br>结束时得到一份凭证", "about 65 minutes<br>one credential at the end", "約 65 分<br>最後に一通の証明", "약 65분<br>마지막에 자격 증명 하나"),
    "rewrite_h": ("重写一条要点", "Rewrite one bullet", "箇条書きを一条書き換える", "불릿 하나를 다시 쓰다"),
    "rewrite_p": (
        "我们指出读者看不见的东西——没有责任人、没有规模、没有决策、没有结果。然后你重写，留下能站住的那一版。",
        "We show what the reader cannot see — no owner, no scale, no decision, no result — then you rewrite it and keep the version that survives.",
        "読み手に見えないものを示す。責任者なし、規模なし、判断なし、結果なし。それから書き直し、残る版を残す。",
        "독자가 볼 수 없는 것을 보여 준다. 담당 없음, 규모 없음, 의사결정 없음, 결과 없음. 그다음 다시 쓰고, 살아남는 버전을 남긴다.",
    ),
    "pressure_h": ("高压轮", "Pressure round", "高圧ラウンド", "고압 라운드"),
    "pressure_p": (
        "五到六个追问，打向你最弱的那一行。下一问从你刚才说的话起，不从脚本起。",
        "Five or six follow-ups that attack your weakest line. The next question starts from what you said last time, not from a script.",
        "いちばん弱い一行を突く、五つか六つの深掘り。次の問いは台本からではなく、直前の発言から始まる。",
        "가장 약한 문장을 파고드는 후속 질문 다섯여섯 개. 다음 질문은 스크립트가 아니라, 방금 한 말에서 시작한다.",
    ),
    "timed_h": ("限时样本", "Timed sample", "制限時間付きサンプル", "시간 제한 샘플"),
    "timed_p": (
        "三十到四十五分钟，用你自己的 AI 工具做一道真实业务题。打分看交付物，也看你如何驱动模型的轨迹。",
        "Thirty to forty-five minutes on a real business task with your own AI stack. What gets scored is the artifact plus the trace of how you drove the model.",
        "自分の AI スタックで、本物の業務課題に三十分から四十五分。採点されるのは成果物と、モデルをどう動かしたかの軌跡だ。",
        "자신의 AI 스택으로 실제 업무 과제에 30–45분. 채점되는 것은 산출물과, 모델을 어떻게 이끌었는지의 기록이다.",
    ),
    "cred_explain_h": ("凭证", "The credential", "証明", "자격 증명"),
    "cred_explain_p": (
        "两项公开权重：交付可用性 60%，AI 编排 40%。一页可放进资料的公开页——打开它不需要登录。",
        "Two published weights: deliverable usability 60%, AI orchestration 40%. A public page you can put in a profile — no login needed to open it.",
        "公開された二つの比重。成果物の使いやすさ 60%、AI オーケストレーション 40%。プロフィールに載せられる公開ページで、開くのにログインは不要。",
        "공개된 두 가지 가중치. 산출물 사용성 60%, AI 오케스트레이션 40%. 프로필에 넣을 수 있는 공개 페이지이며, 여는 데 로그인이 필요 없다.",
    ),
    "credits_h": ("额度。", "Credits.", "クレジット。", "크레딧."),
    "credits_k": ("一次扫描免费<br>其余按次计", "one scan is free<br>the rest is metered", "診断は一回無料<br>あとは従量", "진단 한 번은 무료<br>나머지는 사용량만큼"),
    "plan_start": ("入门", "Start", "スタート", "시작"),
    "plan_start_amt": ("免费", "free", "無料", "무료"),
    "plan_start_note": ("注册即送 20 额度", "20 credits when you sign up", "登録で 20 クレジット", "가입 시 크레딧 20개"),
    "plan_start_1": ("每天 1 次免费扫描，无需账户", "1 free scan / day, no account", "アカウントなしで1日1回無料診断", "계정 없이 하루 1회 무료 진단"),
    "plan_start_2": ("大约 6 次狙击", "About 6 sniper runs", "スナイパー約 6 回", "스나이퍼 약 6회"),
    "plan_start_3": ("公开凭证页", "Public credential page", "公開の証明ページ", "공개 자격 증명 페이지"),
    "create_account": ("创建账户", "Create account", "アカウントを作成", "계정 만들기"),
    "plan_pack": ("额度包", "Credit pack", "クレジットパック", "크레딧 팩"),
    "plan_pack_amt": ("60<small> 额度</small>", "60<small> credits</small>", "60<small> クレジット</small>", "60<small> 크레딧</small>"),
    "plan_pack_note": ("一次性，无订阅", "one-off, no subscription", "都度購入、定期課金なし", "일회성, 구독 없음"),
    "plan_pack_1": ("大约 20 次狙击", "About 20 sniper runs", "スナイパー約 20 回", "스나이퍼 약 20회"),
    "plan_pack_2": ("或 10 轮高压", "Or 10 pressure rounds", "あるいは高圧ラウンド 10 回", "또는 고압 라운드 10회"),
    "plan_pack_3": ("不会过期", "Never expires", "期限なし", "만료되지 않음"),
    "buy_pack": ("购买额度包", "Buy pack", "パックを購入", "팩 구매"),
    "plan_pass": ("赛季通票", "Season pass", "シーズンパス", "시즌 패스"),
    "plan_pass_amt": ("400<small> 额度</small>", "400<small> credits</small>", "400<small> クレジット</small>", "400<small> 크레딧</small>"),
    "plan_pass_note": ("覆盖一个招聘季", "for one recruiting season", "一つの採用シーズン向け", "채용 시즌 하나용"),
    "plan_pass_1": ("包含以上全部", "Everything above", "上記のすべて", "위의 모든 것"),
    "plan_pass_2": ("足够跑完一轮求职", "Enough for a full search", "一連の選考を走れる分量", "한 번의 구직을 끝까지 돌릴 분량"),
    "plan_pass_3": ("新轮次优先", "Priority on new rounds", "新しいラウンドを優先", "새 라운드 우선"),
    "buy_pass": ("购买通票", "Buy pass", "パスを購入", "패스 구매"),
    "paynote_off": ("支付通道接通前，先用邀请码。", "Payments switch on once the store is connected — an invite code works today.", "ストア接続後に決済が有効になります。今は招待コードが使えます。", "스토어가 연결되면 결제가 켜집니다. 지금은 초대 코드를 사용할 수 있습니다."),
    "paynote_stripe_off": ("卡片支付尚未接通 — 请在下方兑换邀请码。", "Card payments are not connected yet — redeem an invite code below.", "カード決済はまだ未接続です。下の招待コードを使ってください。", "카드 결제는 아직 연결되지 않았습니다. 아래 초대 코드를 사용하세요."),
    "paynote_on": ("卡片支付已开通。Stripe 确认后额度即时到账。", "Card payments are on. Credits land the moment Stripe confirms.", "カード決済は有効です。Stripe の確認と同時にクレジットが入ります。", "카드 결제가 켜져 있습니다. Stripe 확인과 동시에 크레딧이 들어옵니다."),
    "invite_code": ("邀请码", "Invite code", "招待コード", "초대 코드"),
    "redeem": ("兑换", "Redeem", "利用する", "사용하기"),
    "landing_footer": ("模型接通前为示例分数 · 不虚构雇主，不做证言墙", "Sample numbers until a model is connected · no invented employers, no testimonial wall", "モデル接続前はサンプル数値 · 架空の雇用主なし、推薦の壁なし", "모델 연결 전에는 예시 점수 · 허구의 고용주 없음, 추천사 벽 없음"),
    "toast_no_checkout": ("没有返回结账链接", "No checkout url returned", "チェックアウト URL が返りませんでした", "결제 URL이 반환되지 않았습니다"),
    "toast_paste_code": ("请先粘贴邀请码", "Paste the code first", "先にコードを貼り付けてください", "먼저 코드를 붙여 넣으세요"),
    "toast_added": ("已增加 {added} 额度 — 现在共有 {credits}", "Added {added} credits — you now have {credits}", "{added} クレジットを追加 — 現在 {credits}", "{added} 크레딧이 추가됨 — 현재 {credits}"),
    # workspace chrome
    "credits_n": ("{n} 额度", "{n} credits", "{n} クレジット", "크레딧 {n}개"),
    "tab_sniper": ("简历狙击", "Resume sniper", "履歴書スナイパー", "이력서 스나이퍼"),
    "tab_sniper_s": ("3 额度 · 分数、缺口、STAR 重写", "3 credits · score, gaps, STAR rewrite", "3 クレジット · スコア、ギャップ、STAR 書き換え", "3 크레딧 · 점수, 공백, STAR 재작성"),
    "tab_mock": ("高压轮", "Pressure round", "高圧ラウンド", "고압 라운드"),
    "tab_mock_s": ("2 额度 · 5–6 个追问", "2 credits · 5–6 follow-ups", "2 クレジット · 5–6 の深掘り", "2 크레딧 · 후속 질문 5–6개"),
    "tab_sample": ("限时样本", "Timed sample", "制限時間付きサンプル", "시간 제한 샘플"),
    "tab_sample_s": ("3 + 5 额度 · 任务、BYOA、凭证", "3 + 5 credits · task, BYOA, credential", "3 + 5 クレジット · 課題、BYOA、証明", "3 + 5 크레딧 · 과제, BYOA, 자격 증명"),
    "target_job": ("目标职位", "Target job", "志望職", "목표 직무"),
    "target_job_p": ("贴上职位原文。已保存的简历会作为比较的另一侧。", "Paste the posting. Your saved resume is used as the other side of the comparison.", "求人票を貼り付けてください。保存済みの履歴書が比較の反対側になります。", "공고를 붙여 넣으세요. 저장된 이력서가 비교의 반대편이 됩니다."),
    "label_resume_file": ("上传简历（PDF / DOCX / TXT）", "Upload a resume (PDF / DOCX / TXT)", "履歴書をアップロード（PDF / DOCX / TXT）", "이력서 업로드 (PDF / DOCX / TXT)"),
    "file_note": ("扫描版 PDF 没有文字层 — 若失败，请改贴文本。", "Scanned PDFs have no text layer — if this fails, paste the text.", "スキャン PDF には文字層がありません。失敗したらテキストを貼ってください。", "스캔 PDF에는 텍스트 레이어가 없습니다. 실패하면 텍스트를 붙여 넣으세요."),
    "file_reading": ("正在读取 {name} …", "Reading {name} …", "{name} を読み込み中…", "{name} 읽는 중…"),
    "file_read": ("已读取 {kind} · {chars} 字 — 请核对后点击保存简历。", "Read {kind} · {chars} characters — review it, then Save resume.", "{kind} を読み込みました · {chars} 文字 — 確認して履歴書を保存してください。", "{kind} 읽음 · {chars}자 — 확인한 뒤 이력서를 저장하세요."),
    "file_fail": ("无法读取 {name}：{msg}", "Could not read {name}: {msg}", "{name} を読めませんでした: {msg}", "{name}을(를) 읽을 수 없음: {msg}"),
    "toast_file_big": ("文件超过 6MB", "File larger than 6MB", "ファイルが 6MB を超えています", "파일이 6MB를 초과합니다"),
    "toast_extracted": ("已抽出简历文本", "Resume text extracted", "履歴書テキストを抽出しました", "이력서 텍스트를 추출했습니다"),
    "label_ws_resume": ("你的简历（保存到档案）", "Your resume (saved to your profile)", "あなたの履歴書（プロフィールに保存）", "내 이력서 (프로필에 저장)"),
    "ph_ws_resume": ("粘贴简历文本", "Paste your resume text", "履歴書のテキストを貼り付け", "이력서 텍스트를 붙여 넣으세요"),
    "save_resume": ("保存简历", "Save resume", "履歴書を保存", "이력서 저장"),
    "resume_loaded": ("已载入保存的简历", "saved resume loaded", "保存済みの履歴書を読み込みました", "저장된 이력서를 불러왔습니다"),
    "resume_saved_short": ("已保存", "saved", "保存しました", "저장됨"),
    "resume_compact": ("简历已保存", "resume saved", "履歴書を保存済み", "이력서 저장됨"),
    "resume_change": ("更改", "change", "変更", "변경"),
    "toast_resume_short": ("这段太短，不像一份简历", "That is too short to be a resume", "短すぎて履歴書とは言えません", "너무 짧아서 이력서로 보기 어렵습니다"),
    "toast_resume_saved": ("简历已保存到档案", "Resume saved to your profile", "履歴書をプロフィールに保存しました", "이력서를 프로필에 저장했습니다"),
    "label_ws_jd": ("职位描述", "Job description", "求人票", "채용 공고"),
    "ph_ws_jd": ("粘贴职位原文", "Paste the posting", "求人票を貼り付け", "공고를 붙여 넣으세요"),
    "sniper_run": ("运行狙击 · 3 额度", "Run sniper · 3 credits", "スナイパーを実行 · 3 クレジット", "스나이퍼 실행 · 3 크레딧"),
    "sniper_working": ("处理中…", "Working…", "処理中…", "처리 중…"),
    "load_sample": ("载入示例", "Load sample", "サンプルを読み込む", "샘플 불러오기"),
    "toast_sample_jd": ("已载入示例职位", "Sample job loaded", "サンプル求人を読み込みました", "샘플 공고를 불러왔습니다"),
    "result": ("结果", "Result", "結果", "결과"),
    "star_rewrite": ("STAR 重写", "Star rewrite", "STAR 書き換え", "STAR 재작성"),
    "sniper_empty": ("运行狙击后将在这里看到重写。", "Run the sniper to see rewrites.", "スナイパーを実行すると書き換えが表示されます。", "스나이퍼를 실행하면 재작성이 표시됩니다."),
    "no_rewrites": ("没有返回重写。", "No rewrites returned.", "書き換えは返りませんでした。", "재작성이 반환되지 않았습니다."),
    "before": ("改前", "before", "変更前", "수정 전"),
    "missing_kw": ("缺失关键词：{list}", "Missing keywords: {list}", "欠けているキーワード: {list}", "누락된 키워드: {list}"),
    "toast_need_jd": ("请先粘贴职位描述", "Paste a job description first", "先に求人票を貼り付けてください", "먼저 채용 공고를 붙여 넣으세요"),
    "toast_job_captured": ("已从扩展抓取职位", "Job captured from the extension", "拡張機能から求人を取り込みました", "확장 프로그램에서 공고를 가져왔습니다"),
    "captured": ("已抓取：{title}", "Captured: {title}", "取り込み済み: {title}", "가져옴: {title}"),
    "mock_h": ("高压轮", "Pressure round", "高圧ラウンド", "고압 라운드"),
    "mock_p": ("面试官会读你的目标职位和已记录的短板。一次一问，没有恭维。", "The interviewer reads your target job and your saved weaknesses. One question at a time, no praise.", "面接官は志望職と記録済みの弱点を読む。一度に一問、称賛はない。", "면접관이 목표 직무와 저장된 약점을 읽는다. 한 번에 한 질문, 칭찬은 없다."),
    "interviewer": ("面试官", "Interviewer", "面接官", "면접관"),
    "mock_empty": ("请先在狙击页粘贴职位描述，然后开始这一轮。", "Paste a job description in the sniper tab first, then start the round.", "先にスナイパーのタブで求人票を貼り、ラウンドを始めてください。", "먼저 스나이퍼 탭에 채용 공고를 붙인 뒤 라운드를 시작하세요."),
    "start_round": ("开始这一轮", "Start round", "ラウンドを開始", "라운드 시작"),
    "starting": ("正在开始…", "Starting…", "開始しています…", "시작하는 중…"),
    "end_debrief": ("结束并生成复盘", "End & generate debrief", "終了して振り返りを生成", "종료하고 디브리프 생성"),
    "writing_debrief": ("正在写复盘…", "Writing debrief…", "振り返りを書いています…", "디브리프를 작성하는 중…"),
    "your_answer": ("你的回答", "Your answer", "あなたの回答", "당신의 답변"),
    "one_para": ("一段即可", "One paragraph", "一段落で", "한 문단으로"),
    "speak": ("口述回答", "Speak the answer", "回答を話す", "답변 말하기"),
    "speaking": ("正在听… 点击停止", "Listening… click to stop", "聞き取り中… クリックで停止", "듣는 중… 클릭하면 중지"),
    "speech_off": ("此浏览器不支持语音", "Speech not supported in this browser", "このブラウザは音声入力に未対応です", "이 브라우저는 음성을 지원하지 않습니다"),
    "toast_speech_fail": ("语音失败 — 请改用键盘", "Speech failed — type it instead", "音声に失敗しました。キーボードで入力してください", "음성에 실패했습니다. 키보드로 입력하세요"),
    "toast_mic_fail": ("无法启动麦克风", "Could not start the microphone", "マイクを起動できませんでした", "마이크를 시작할 수 없습니다"),
    "ph_answer": ("像当场口头回答那样写", "Answer as you would out loud", "声に出すつもりで書いてください", "소리 내어 말하듯 답하세요"),
    "send_answer": ("发送回答", "Send answer", "回答を送信", "답변 보내기"),
    "sending": ("发送中…", "Sending…", "送信中…", "보내는 중…"),
    "no_debrief": ("还没有复盘。", "No debrief yet.", "まだ振り返りはありません。", "아직 디브리프가 없습니다."),
    "toast_write_answer": ("请先写回答", "Write an answer first", "先に回答を書いてください", "먼저 답변을 작성하세요"),
    "toast_start_round": ("请先开始这一轮", "Start the round first", "先にラウンドを開始してください", "먼저 라운드를 시작하세요"),
    "round_n": ("大约 6 轮中的第 {n} 轮", "Round {n} of about 6", "約 6 ラウンド中の {n}", "약 6라운드 중 {n}라운드"),
    "you": ("你", "You", "あなた", "나"),
    "follow_up": ("追问 {n}", "Follow-up {n}", "深掘り {n}", "후속 질문 {n}"),
    "score_n": ("得分 {n} / 100", "score {n} / 100", "スコア {n} / 100", "점수 {n} / 100"),
    "verdict": ("判断", "Verdict", "判定", "판정"),
    "highs": ("亮点", "Highs", "良かった点", "잘한 점"),
    "fatal": ("致命处", "Fatal", "致命的な点", "치명적 부분"),
    "better_answer": ("更好的答法", "Better answer", "よりよい答え方", "더 나은 답변"),
    "weakness_tags": ("已更新短板标签：{list}", "Weakness tags updated: {list}", "弱点タグを更新: {list}", "약점 태그 업데이트: {list}"),
    "timed_task": ("限时任务", "Timed task", "制限時間付き課題", "시간 제한 과제"),
    "task_start_hint": ("开始这一轮，会根据目标职位生成任务。", "Start the round to generate a task from your target job.", "ラウンドを開始すると、志望職から課題が作られます。", "라운드를 시작하면 목표 직무에서 과제가 만들어집니다."),
    "w_usable": ("交付可用性", "deliverable usability", "成果物の使いやすさ", "산출물 사용성"),
    "w_orch": ("AI 编排", "AI orchestration", "AI オーケストレーション", "AI 오케스트레이션"),
    "time_limit": ("时限", "time limit", "制限時間", "제한 시간"),
    "start_session": ("开始会话 · 3 额度", "Start session · 3 credits", "セッション開始 · 3 クレジット", "세션 시작 · 3 크레딧"),
    "generating_task": ("正在生成任务…", "Generating task…", "課題を生成しています…", "과제를 생성하는 중…"),
    "session_started": ("会话 {id} 已开始", "Session {id} started", "セッション {id} を開始しました", "세션 {id}이(가) 시작됨"),
    "label_byoa_url": ("你自己的代理（可选）", "Your own agent (optional)", "自分のエージェント（任意）", "내 에이전트 (선택)"),
    "label_model": ("模型", "Model", "モデル", "모델"),
    "label_byoa_key": ("密钥（加密存于服务器，不会回显）", "Key (stored encrypted on the server, never shown back)", "キー（サーバーに暗号化保存、再表示なし）", "키 (서버에 암호화 저장, 다시 보여 주지 않음)"),
    "save_agent": ("保存代理配置", "Save agent config", "エージェント設定を保存", "에이전트 설정 저장"),
    "toast_agent_saved": ("代理配置已保存", "Agent config saved", "エージェント設定を保存しました", "에이전트 설정을 저장했습니다"),
    "collab_trace": ("协作轨迹", "Collab trace", "協働トレース", "협업 기록"),
    "log": ("记录", "Log", "ログ", "로그"),
    "log_hint": ("你发出的提示和得到的回复会被记录，用于打分。", "Prompts you send and replies you get are recorded for scoring.", "送ったプロンプトと返ってきた応答は、採点のために記録されます。", "보낸 프롬프트와 받은 응답은 채점을 위해 기록됩니다."),
    "ph_agent": ("向你的代理下达指令…", "Direct your agent…", "エージェントへの指示…", "에이전트에게 지시…"),
    "run": ("运行", "Run", "実行", "실행"),
    "deliverable": ("交付物", "Deliverable", "成果物", "산출물"),
    "label_memo": ("一页备忘", "One-page memo", "1ページのメモ", "1페이지 메모"),
    "memo_default": (
        "根因备忘\n1. 问题出在哪里：\n2. 我会上线的流程：\n3. 如何判断它有效：",
        "Root cause memo\n1. Where it breaks:\n2. The flow I would ship:\n3. How I would know it worked:",
        "根本原因メモ\n1. どこで壊れているか：\n2. 出荷する流れ：\n3. うまくいったと知る方法：",
        "근본 원인 메모\n1. 어디서 깨지는지:\n2. 내가 출시할 흐름:\n3. 효과가 있는지 아는 방법:",
    ),
    "submit_score": ("提交评分 · 5 额度", "Submit for scoring · 5 credits", "採点に提出 · 5 クレジット", "채점 제출 · 5 크레딧"),
    "scoring": ("正在评分…", "Scoring…", "採点中…", "채점 중…"),
    "toast_type_prompt": ("请先输入提示", "Type a prompt first", "先にプロンプトを入力してください", "먼저 프롬프트를 입력하세요"),
    "toast_start_session": ("请先开始会话", "Start the session first", "先にセッションを開始してください", "먼저 세션을 시작하세요"),
    "toast_too_short": ("太短，无法评分", "Too short to score", "短すぎて採点できません", "너무 짧아서 채점할 수 없습니다"),
    "cred_ws_h": ("作品样本凭证", "Work sample credential", "ワークサンプルの証明", "작업 샘플 자격 증명"),
    "usable_60": ("交付可用性 · 60%", "deliverable usability · 60%", "成果物の使いやすさ · 60%", "산출물 사용성 · 60%"),
    "orch_40": ("AI 编排 · 40%", "AI orchestration · 40%", "AI オーケストレーション · 40%", "AI 오케스트레이션 · 40%"),
    "copy_link": ("复制公开链接", "Copy the public link", "公開リンクをコピー", "공개 링크 복사"),
    "toast_link_copied": ("链接已复制", "Link copied", "リンクをコピーしました", "링크를 복사했습니다"),
    "cred_caption_t": ("一次限时作品样本，按公开权重评为 {total}/100。核验：{url}", "One timed work sample, scored {total}/100 with published weights. Verify: {url}", "制限時間付きのワークサンプル一回、公開比重で {total}/100。検証: {url}", "시간 제한 작업 샘플 한 번, 공개 가중치로 {total}/100. 검증: {url}"),
    "grade_created": ("等级 {grade} · 已生成凭证", "Grade {grade} · credential created", "等級 {grade} · 証明を作成しました", "등급 {grade} · 자격 증명 생성됨"),
    "ws_footer": ("额度按次扣除 · 失败的调用不扣费", "Credits are spent per action · a failed call is not charged", "クレジットは操作ごとに消費 · 失敗した呼び出しは課金しません", "크레딧은 동작마다 차감 · 실패한 호출은 청구하지 않음"),
    "agent": ("代理", "Agent", "エージェント", "에이전트"),
    "debrief": ("复盘", "Debrief", "振り返り", "디브리프"),
    # auth
    "auth_login_h": ("登录", "Sign in", "サインイン", "로그인"),
    "auth_register_h": ("创建账户", "Create your account", "アカウントを作成", "계정 만들기"),
    "auth_login_note": ("档案、额度和凭证都记在这个账户上。", "Your profile, credits and credentials are on this account.", "プロフィール、クレジット、証明はこのアカウントに紐づきます。", "프로필, 크레딧, 자격 증명은 이 계정에 연결됩니다."),
    "auth_register_note": ("送 20 额度。不需要绑卡。", "20 credits on the house. No card.", "20 クレジットを進呈。カードは不要。", "크레딧 20개를 드립니다. 카드는 필요 없습니다."),
    "continue_with": ("使用以下方式继续", "Continue with", "次の方法で続行", "다음으로 계속"),
    "or_email": ("或使用邮箱和密码", "or use an email and password", "またはメールとパスワード", "또는 이메일과 비밀번호 사용"),
    "email": ("邮箱", "Email", "メール", "이메일"),
    "name": ("姓名", "Name", "名前", "이름"),
    "university": ("大学（选填）", "University (optional)", "大学（任意）", "대학 (선택)"),
    "password": ("密码", "Password", "パスワード", "비밀번호"),
    "already": ("已有账户？", "Already have one?", "すでに持っていますか？", "이미 계정이 있나요?"),
    "no_account": ("还没有账户？", "No account?", "アカウントはありませんか？", "계정이 없나요?"),
    "create_one": ("创建一个", "Create one", "作成する", "만들기"),
    "toast_auth_off": ("{label} 尚未接通。", "{label} isn't connected yet.", "{label} はまだ接続されていません。", "{label}이(가) 아직 연결되지 않았습니다."),
    "toast_auth_state": ("登录已过期，请再试一次。", "Sign-in expired. Try again.", "サインインの有効期限が切れました。もう一度どうぞ。", "로그인이 만료되었습니다. 다시 시도하세요."),
    "toast_auth_fail": ("无法使用 {label} 登录。请换一种方式或改用邮箱。", "Couldn't sign in with {label}. Try another method or email.", "{label} でサインインできませんでした。別の方法かメールを試してください。", "{label}(으)로 로그인할 수 없습니다. 다른 방법이나 이메일을 시도하세요."),
    "toast_need_email_pw": ("需要填写邮箱和密码", "Email and password required", "メールとパスワードが必要です", "이메일과 비밀번호가 필요합니다"),
    "preview_enter": ("免密进入", "Enter without a password", "パスワードなしで入る", "비밀번호 없이 입장"),
    "preview_working": ("正在进入…", "Entering…", "入っています…", "입장하는 중…"),
    "preview_user": ("预览", "Preview", "プレビュー", "미리보기"),
    "or_code": ("或用邮箱收取登录码", "or email a login code", "またはメールでログインコード", "또는 이메일로 로그인 코드 받기"),
    "send_code": ("发送登录码", "Send login code", "ログインコードを送る", "로그인 코드 보내기"),
    "sending_code": ("正在发送…", "Sending…", "送信中…", "보내는 중…"),
    "code_label": ("登录码", "Login code", "ログインコード", "로그인 코드"),
    "ph_code": ("6 位数字", "6-digit code", "6 桁の数字", "숫자 6자리"),
    "code_sign_in": ("用登录码进入", "Sign in with code", "コードで入る", "코드로 로그인"),
    "toast_mail_off": ("邮件通道尚未接通。请用「免密进入」先看。", "The mail channel is not connected yet. Use Enter without a password to look now.", "メール送信はまだつながっていません。「パスワードなしで入る」で先に見てください。", "메일 채널이 아직 연결되지 않았습니다. 「비밀번호 없이 입장」으로 먼저 보세요."),
    "toast_code_sent": ("登录码已发送，10 分钟内有效。", "Login code sent. It expires in 10 minutes.", "ログインコードを送りました。10 分で失効します。", "로그인 코드를 보냈습니다. 10분 후 만료됩니다."),
    "toast_need_email": ("请先填写邮箱", "Enter your email first", "先にメールを入力してください", "먼저 이메일을 입력하세요"),
    "toast_need_code": ("请先填写登录码", "Enter the login code first", "先にログインコードを入力してください", "먼저 로그인 코드를 입력하세요"),

    "brand_wechat": ("微信", "WeChat", "WeChat", "WeChat"),
    "this_method": ("此方式", "this method", "この方法", "이 방법"),
    "continue": ("继续", "Continue", "続行", "계속"),
    # notices
    "signed_out": ("已退出", "Signed out", "サインアウトしました", "로그아웃됨"),
    "signed_out_note": ("额度仍保留在账户上。", "Your credits stay on the account.", "クレジットはアカウントに残ります。", "크레딧은 계정에 남아 있습니다."),
    "back_landing": ("返回首页", "Back to landing", "ランディングに戻る", "랜딩으로 돌아가기"),
    "no_credential": ("没有这份凭证", "No such credential", "そのような証明はありません", "해당 자격 증명이 없습니다"),
    "admin_token": ("需要管理令牌", "Admin token required", "管理トークンが必要です", "관리 토큰이 필요합니다"),
    "not_found_h": ("404", "404", "404", "404"),
    "not_found_p": ("这个地址下什么也没有。", "Nothing at this address.", "このアドレスには何もありません。", "이 주소에는 아무 것도 없습니다."),
    "error_h": ("出了点问题", "Something broke", "問題が起きました", "문제가 생겼습니다"),
    "error_p": ("已经记下来。请再试一次。", "We logged it. Try again.", "記録しました。もう一度試してください。", "기록해 두었습니다. 다시 시도하세요."),
    # admin
    "admin_h": ("邀请码", "Invite codes", "招待コード", "초대 코드"),
    "admin_k": ("仅限管理<br>一码一兑", "admin only<br>one code = one redemption", "管理者のみ<br>コード一つにつき一回", "관리자 전용<br>코드 하나당 한 번"),
    "credits_per_code": ("每个码的额度", "Credits per code", "コードあたりのクレジット", "코드당 크레딧"),
    "how_many": ("生成几个", "How many", "いくつ", "몇 개"),
    "note_for": ("备注（给谁用）", "Note (who it is for)", "メモ（誰向けか）", "메모 (누구용인지)"),
    "ph_note": ("校园试点", "campus pilot", "学内パイロット", "캠퍼스 파일럿"),
    "generate": ("生成", "Generate", "生成", "생성"),
    "generating": ("正在生成…", "Generating…", "生成中…", "생성하는 중…"),
    "latest_codes": ("最近的码", "Latest codes", "最新のコード", "최근 코드"),
    "th_code": ("码", "code", "コード", "코드"),
    "th_credits": ("额度", "credits", "クレジット", "크레딧"),
    "th_note": ("备注", "note", "メモ", "메모"),
    "th_state": ("状态", "state", "状態", "상태"),
    "th_made": ("生成时间", "made", "作成", "생성됨"),
    "used": ("已用", "used", "使用済み", "사용됨"),
    "unused": ("未用", "unused", "未使用", "미사용"),
    "no_codes": ("还没有邀请码。", "No codes yet.", "まだコードはありません。", "아직 코드가 없습니다."),
    "made_codes": ("已生成：{codes} — 刷新页面后出现在表中。", "Made: {codes} — reload to see them in the table.", "作成: {codes} — 再読み込みすると表に出ます。", "생성됨: {codes} — 새로고침하면 표에 나타납니다."),
    "admin_footer": ("一码一人；首次兑换后即作废。", "Give a code to one person; it burns on first redemption.", "コードは一人に一つ。最初の利用で失効します。", "코드는 한 사람에게. 첫 사용 후 소멸합니다."),
    # verify
    "verify_h": ("已验证的作品样本", "Verified work sample", "検証済みワークサンプル", "검증된 작업 샘플"),
    "verify_k": ("公开页<br>无需登录", "public page<br>no login required", "公開ページ<br>ログイン不要", "공개 페이지<br>로그인 불필요"),
    "work_sample": ("作品样本", "Work sample", "ワークサンプル", "작업 샘플"),
    "target_role": ("目标职位", "Target role", "志望職", "목표 직무"),
    "candidate": ("候选人", "Candidate", "候補者", "후보자"),
    "deliv_quality": ("交付质量", "deliverable quality", "成果物の質", "산출물 품질"),
    "ai_orch": ("AI 编排", "AI orchestration", "AI オーケストレーション", "AI 오케스트레이션"),
    "time_sampled": ("时限 {min} 分钟 · 采样于 {date}", "Time limit {min} min · sampled on {date}", "制限時間 {min} 分 · 実施日 {date}", "제한 시간 {min}분 · 실시일 {date}"),
    "eval_summary": ("评估摘要", "Evaluator summary", "評価の要約", "평가 요약"),
    "no_summary": ("暂无摘要。", "No summary.", "要約はまだありません。", "아직 요약이 없습니다."),
    "deliv_excerpt": ("交付物（摘录）", "Deliverable (excerpt)", "成果物（抜粋）", "산출물 (발췌)"),
    "grade_n": ("等级 {grade}", "Grade {grade}", "等級 {grade}", "등급 {grade}"),
    "verify_weights": (
        "公开权重：交付可用性 60%，AI 编排 40%。本页即证据——上方的交付物，以及背后的协作轨迹。",
        "Published weights: deliverable usability 60%, AI orchestration 40%. This page is the evidence — the artifact above and the collaboration trace behind it.",
        "公開比重：成果物の使いやすさ 60%、AI オーケストレーション 40%。このページが証拠です。上の成果物と、その背後の協働の軌跡。",
        "공개 가중치: 산출물 사용성 60%, AI 오케스트레이션 40%. 이 페이지가 증거다. 위의 산출물과 그 뒤의 협업 기록.",
    ),
    "verify_caption": ("Career Sandbox · 作品样本凭证 · verify.sandbox", "Career Sandbox · work sample credential · verify.sandbox", "Career Sandbox · ワークサンプル証明 · verify.sandbox", "Career Sandbox · 작업 샘플 자격 증명 · verify.sandbox"),
    "print_pdf": ("打印 / 另存为 PDF", "Print / Save as PDF", "印刷 / PDF で保存", "인쇄 / PDF로 저장"),
    "verify_footer": ("此凭证来自一次限时会话 · 无客户商标 · 不虚构雇主", "This credential was generated from one timed session · no client logos · no invented employers", "この証明は制限時間付きのセッション一回から生成 · 顧客ロゴなし · 架空の雇用主なし", "이 자격 증명은 시간 제한 세션 한 번에서 생성됨 · 고객 로고 없음 · 허구의 고용주 없음"),
}

for key, vals in _S.items():
    zh, en, ja, ko = vals
    I18N["zh"][key] = zh
    I18N["en"][key] = en
    I18N["ja"][key] = ja
    I18N["ko"][key] = ko


def js() -> str:
    payload = json.dumps(I18N, ensure_ascii=False, separators=(",", ":"))
    payload = payload.replace("<", "\\u003c")
    codes = [item["code"] for item in LANGS]
    options = json.dumps(list(LANGS), ensure_ascii=False, separators=(",", ":"))
    options = options.replace("<", "\\u003c")
    return (
        f"const I18N={payload};\n"
        f"const CS_LANGS={json.dumps(codes, separators=(',', ':'))};\n"
        f"const CS_LANG_OPTIONS={options};\n"
        f"const CS_LANG_KEY={json.dumps(STORAGE_KEY)};\n"
        f"const CS_LANG_DEFAULT={json.dumps(DEFAULT)};\n"
    )


I18N_JS = js()

if __name__ == "__main__":
    missing = []
    keys = list(_S)
    for lang in I18N:
        for k in keys:
            if k not in I18N[lang] or I18N[lang][k] == "":
                missing.append((lang, k))
    print("keys", len(keys), "langs", list(I18N), "missing", missing or "none")
    print("js bytes", len(I18N_JS))
