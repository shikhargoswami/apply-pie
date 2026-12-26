// Practice interviews: the set-up form and the interview room (jobagent/interview.py streams each reply as
// newline-delimited JSON: {"type":"text"}, then {"type":"done"} or {"type":"error"}).
(() => {
  // ---- set-up: picking a job fills its description and hides the free-text role
  const setup = document.querySelector("[data-interview-setup]");
  if (setup) {
    const select = setup.querySelector("[data-job-select]");
    const desc = setup.querySelector("[data-desc-box]");
    const role = setup.querySelector("[data-role-field]");
    select.addEventListener("change", () => {
      const opt = select.selectedOptions[0];
      role.hidden = Boolean(select.value);
      if (!desc.dataset.edited) desc.value = opt.dataset.desc || "";
    });
    desc.addEventListener("input", () => { desc.dataset.edited = "1"; });
  }

  const room = document.querySelector("[data-interview]");
  if (!room) return;
  const id = room.dataset.interview;
  const log = room.querySelector("[data-log]");
  const form = room.querySelector("form[data-answer]");
  const box = form.querySelector("textarea");
  const send = form.querySelector("[data-send]");
  const progress = room.querySelector("[data-progress]");
  const timer = room.querySelector("[data-timer]");
  const mic = room.querySelector("[data-mic]");
  const speakToggle = room.querySelector("[data-speak]");

  const bubble = (role, text) => {
    const el = document.createElement("div");
    el.className = `msg ${role}`;
    const p = document.createElement("p");
    p.textContent = text;  // never HTML: the text comes from a model
    el.appendChild(p);
    log.appendChild(el);
    el.scrollIntoView({ block: "end", behavior: "smooth" });
    return el;
  };
  const ready = (on) => { box.disabled = send.disabled = !on; if (on) box.focus(); };

  // ---- reading the interviewer aloud: Google's human voice when the server has it (data-voice), otherwise the
  // browser's own text-to-speech
  const synth = window.speechSynthesis;
  const cloud = room.dataset.voice === "google";
  let utters = [], pending = null, audio = null;
  // The most human-sounding voice on this device: neural/online voices (Edge "Natural", Chrome "Google",
  // Apple "Premium"/"Enhanced") beat the old built-in ones; Indian English first.
  const voiceScore = (v) => {
    if (!/^en/i.test(v.lang) || /compact|espeak|albert|bad news|bells|boing|bubbles|cellos|jester|organ|superstar|trinoids|whisper|wobble|zarvox/i.test(v.name)) return -1;
    return (/natural|neural/i.test(v.name) ? 8 : /online|premium|enhanced/i.test(v.name) ? 6 : /google/i.test(v.name) ? 5 : 0)
      + (/en[-_]IN/i.test(v.lang) ? 3 : /en[-_](GB|US)/i.test(v.lang) ? 1 : 0) + (v.localService ? 0 : 1);
  };
  let voice = null;
  const pickVoice = () => {
    voice = synth.getVoices().map((v) => [voiceScore(v), v]).filter(([s]) => s >= 0)
      .sort((a, b) => b[0] - a[0]).map(([, v]) => v)[0] || null;
  };
  const say = (text) => {
    if (!synth) return;
    if (!voice) pickVoice();
    // One utterance per sentence: natural pauses, and Chrome cuts off long utterances. Kept in a variable,
    // because Chrome drops utterances it garbage-collects.
    utters = text.split(/(?<=[.!?])\s+/).map((s) => s.trim()).filter(Boolean).map((s) => {
      const u = new SpeechSynthesisUtterance(s);
      if (voice) u.voice = voice;
      u.lang = voice ? voice.lang : "en-IN";
      u.rate = 0.98;
      return u;
    });
    const go = () => { synth.resume(); utters.forEach((u) => synth.speak(u)); };  // resume: Chrome can get stuck paused
    if (synth.speaking || synth.pending) { synth.cancel(); setTimeout(go, 150); }  // speak right after cancel is skipped
    else go();
  };
  const stop = () => {
    if (audio) { const a = audio; audio = null; a.pause(); }
    if (synth) synth.cancel();
  };
  const play = ({ text, idx }) => {  // idx: the interviewer line's number, which the server turns into audio
    stop();
    if (!cloud || idx == null) { if (synth) say(text); return; }
    const a = audio = new Audio(`/interview/${id}/voice/${idx}`);
    const fallback = () => { if (audio === a) { audio = null; if (synth) say(text); } };  // not after stop()
    a.onerror = fallback;
    a.play().catch(fallback);
  };
  // Browsers only play sound once the user has clicked or typed on this page; until then, keep the line for later.
  const activated = () => !navigator.userActivation || navigator.userActivation.hasBeenActive;
  const speak = (line) => {
    if (!speakToggle.checked || !line.text) return;
    if (activated()) play(line);
    else pending = line;
  };
  const flush = () => { if (pending && speakToggle.checked) play(pending); pending = null; };
  document.addEventListener("pointerdown", flush);
  document.addEventListener("keydown", flush);
  const lastQuestion = () => {
    const all = log.querySelectorAll(".msg.interviewer:not(.typing)");
    const el = all[all.length - 1];
    return el ? { text: el.querySelector("p").textContent, idx: el.dataset.idx ?? null } : { text: "" };
  };
  if (!synth && !cloud) speakToggle.closest("label").hidden = true;
  else {
    if (synth) {
      pickVoice();
      synth.addEventListener("voiceschanged", pickVoice);  // most browsers load their voice list late
    }
    speakToggle.checked = localStorage.getItem("interviewSpeak") === "1";
    speakToggle.addEventListener("change", () => {
      localStorage.setItem("interviewSpeak", speakToggle.checked ? "1" : "0");
      pending = null;
      const q = lastQuestion();
      if (speakToggle.checked && q.text) play(q);  // switching it on reads the current question at once
      else if (!speakToggle.checked) stop();
    });
  }

  // ---- speaking answers (browser speech recognition, where supported)
  const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  let rec = null;
  const stopMic = () => { if (rec) rec.stop(); };
  if (Recognition) {
    mic.hidden = false;
    mic.addEventListener("click", () => {
      if (rec) return stopMic();
      rec = new Recognition();
      rec.lang = "en-IN";
      rec.continuous = true;
      rec.interimResults = true;
      const before = box.value ? `${box.value.trim()} ` : "";
      rec.onresult = (e) => { box.value = before + Array.from(e.results, (r) => r[0].transcript).join(" "); };
      rec.onend = () => { rec = null; mic.classList.remove("on"); mic.querySelector("span").textContent = "Speak"; };
      rec.onerror = () => rec && rec.stop();
      rec.start();
      mic.classList.add("on");
      mic.querySelector("span").textContent = "Stop";
    });
  }

  // ---- the clock (the server keeps its own; this is only what the candidate sees)
  const ends = new Date(room.dataset.started).getTime() + Number(room.dataset.minutes) * 60000;
  const tick = () => {
    const left = Math.round((ends - Date.now()) / 1000);
    timer.textContent = left > 0 ? `${Math.floor(left / 60)}:${String(left % 60).padStart(2, "0")} left` : "Time's up";
    timer.classList.toggle("warn", left < 120);
  };
  tick();
  setInterval(tick, 1000);

  const finish = () => {
    form.hidden = true;
    room.querySelector("[data-done]").hidden = false;
    const since = Date.now();
    const talking = () => (audio && !audio.paused && !audio.ended) || (synth && synth.speaking);
    const wait = () => (talking() && Date.now() - since < 20000 ? setTimeout(wait, 500)  // let the goodbye finish
      : (location.href = `/interview/${id}/report`));
    setTimeout(wait, 2500);
  };

  // ---- one turn: send the answer, stream the reply
  let busy = false;
  const turn = async (answer, show = true) => {
    if (busy) return;
    busy = true;
    ready(false);
    stopMic();
    if (answer && show) bubble("candidate", answer);
    const el = bubble("interviewer typing", "");
    const p = el.querySelector("p");
    stop();  // the candidate has answered: stop reading the last question
    let text = "", ended = false, failed = false, said = null;
    try {
      const res = await fetch(`/interview/${id}/turn`, { method: "POST", body: new URLSearchParams({ answer }) });
      if (!res.ok) throw new Error(await res.text());
      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buf = "";
      for (;;) {
        const { value, done } = await reader.read();
        if (done) break;
        buf += decoder.decode(value, { stream: true });
        let nl;
        while ((nl = buf.indexOf("\n")) >= 0) {
          const line = buf.slice(0, nl);
          buf = buf.slice(nl + 1);
          if (!line) continue;
          const ev = JSON.parse(line);
          if (ev.type === "text") {
            text += ev.text;
            p.textContent = text;
            el.classList.remove("typing");
          } else if (ev.type === "done") {
            ended = ev.ended;
            said = ev.turn ?? null;
            if (said != null) el.dataset.idx = said;
            if (ev.phase === "questions") progress.textContent = `Question ${ev.question} of ${ev.of}`;
            else if (ev.phase === "candidate_questions") progress.textContent = "Your questions";
          } else if (ev.type === "error") {
            failed = true;
            p.textContent = ev.message;
          }
        }
      }
    } catch (e) {
      failed = true;
      p.textContent = (e && e.message && e.message.length < 120 ? e.message : "") || "Connection lost.";
    }
    el.classList.remove("typing");
    busy = false;
    if (failed) {
      el.className = "msg error";
      if (answer) box.value = answer;  // resending the same answer is safe: the server ignores duplicates
      const retry = document.createElement("button");
      retry.type = "button";
      retry.className = "btn secondary sm";
      retry.textContent = "Try again";
      retry.onclick = () => { el.remove(); box.value = ""; turn(answer, false); };
      el.appendChild(retry);
      ready(true);
      return;
    }
    speak({ text, idx: said });
    if (ended) return finish();
    ready(true);
  };

  form.addEventListener("submit", (e) => {
    e.preventDefault();
    const answer = box.value.trim();
    if (!answer) return box.focus();
    box.value = "";
    turn(answer);
  });
  box.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) form.requestSubmit();
  });

  if (room.dataset.empty === "1") turn("");  // a new interview: the interviewer opens
  else {
    const last = log.lastElementChild;
    if (last && last.classList.contains("candidate")) turn("");  // reply lost (closed tab): ask again
    else ready(true);
  }
})();
