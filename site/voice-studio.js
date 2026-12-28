(() => {
  const host = document.getElementById("voice-studio");
  const root = host.attachShadow({ mode: "open" });
  let started = false;
  const mount = async () => {
    if (host.hidden || started) return;
    started = true;
    root.textContent = "Opening Voice Studio…";
    try {
      const response = await fetch("/static/voice-studio.html");
      if (!response.ok) throw Error();
      root.innerHTML = await response.text();
      initialize();
    } catch {
      started = false;
      root.textContent = "Voice Studio could not load. Please reopen this tab.";
    }
  };
  new MutationObserver(mount).observe(host, {
    attributes: true,
    attributeFilter: ["hidden"],
  });
  mount();
  function initialize() {
    const $ = (id) => root.getElementById(id),
      bind = (id, fn) => ($(id).onclick = fn);
    const say = (id, s) => ($(id).textContent = s);
    let rows = [],
      ctx,
      next = 0,
      sources = [],
      chunks = [],
      url,
      task,
      paused = false,
      active = false;
    function tab(name) {
      if (name !== "tts" && (active || sources.length)) $("stop").click();
      if (name !== "stt") endRecording();
      $("clip").pause();
      $("listen").pause();
      root
        .querySelectorAll("section")
        .forEach((s) => (s.hidden = s.id !== name));
      root
        .querySelectorAll("nav button")
        .forEach((b) => b.classList.toggle("on", b.dataset.tab === name));
      if (name === "library" && !rows.length) load();
    }
    root
      .querySelectorAll("nav button")
      .forEach((b) => (b.onclick = () => tab(b.dataset.tab)));
    async function post(path, data, signal) {
      const raw = data instanceof Int16Array;
      const r = await fetch("/api/studio/" + path, {
        method: "POST",
        headers: {
          "X-Zomi": "1",
          "Content-Type": raw ? "application/octet-stream" : "application/json",
        },
        body: raw ? data : JSON.stringify(data),
        signal,
      });
      if (r.status === 429)
        throw Error("Request limit reached. Wait one minute, then retry.");
      if (!r.ok)
        throw Error(
          r.status === 400
            ? (await r.json()).detail
            : "Speech service unavailable or busy. Please retry shortly.",
        );
      return path === "speak"
        ? new Int16Array(await r.arrayBuffer())
        : r.json();
    }
    function count() {
      say("count", $("text").value.length.toLocaleString() + " characters");
      $("phrases").hidden = true;
    }
    $("text").oninput = count;
    bind("example", () => {
      if (!$("text").value || confirm("Replace the current text?")) {
        $("text").value = "Na dam maw? An na ne khin hiam? Kei ka dam hi.";
        count();
      }
    });
    $("speed").oninput = () =>
      say("value", Number($("speed").value).toFixed(2) + "×");
    bind("preview", async () => {
      try {
        const p = await post("preview", { text: $("text").value });
        say("phrases", p.map((x) => x[1]).join("\n"));
        $("phrases").hidden = false;
      } catch (e) {
        say("status", e.message);
      }
    });
    function wav(parts) {
      const len = parts.reduce((a, b) => a + b.byteLength, 0),
        h = new DataView(new ArrayBuffer(44));
      function tag(i, s) {
        [...s].forEach((c, k) => h.setUint8(i + k, c.charCodeAt(0)));
      }
      tag(0, "RIFF");
      tag(8, "WAVEfmt ");
      tag(36, "data");
      for (const [i, n] of [
        [4, len + 36],
        [16, 16],
        [24, 16000],
        [28, 32000],
        [40, len],
      ])
        h.setUint32(i, n, true);
      for (const [i, n] of [
        [20, 1],
        [22, 1],
        [32, 2],
        [34, 16],
      ])
        h.setUint16(i, n, true);
      return new Blob([h, ...parts], { type: "audio/wav" });
    }
    function schedule(pcm) {
      const b = ctx.createBuffer(1, pcm.length, 16000),
        y = b.getChannelData(0);
      for (let i = 0; i < pcm.length; i++) y[i] = pcm[i] / 32768;
      const s = ctx.createBufferSource();
      s.buffer = b;
      s.connect(ctx.destination);
      next = Math.max(next, ctx.currentTime + 0.025);
      s.start(next);
      next += b.duration;
      sources.push(s);
      s.onended = () => {
        sources = sources.filter((v) => v !== s);
        controls();
      };
      controls();
    }
    function controls() {
      $("pause").disabled = !sources.length && !chunks.length;
      $("stop").disabled = !active && !sources.length;
      say("pause", sources.length && !paused ? "Ⅱ" : "▷");
    }
    function halt() {
      task?.abort();
      for (const s of sources) s.stop();
      sources = [];
      next = 0;
      paused = false;
      ctx?.resume();
      controls();
    }
    bind("stop", () => {
      halt();
      say("status", "Stopped. Press play to hear the generated portion.");
    });
    bind("pause", () => {
      if (!sources.length) {
        next = 0;
        chunks.forEach(schedule);
      } else {
        paused = !paused;
        paused ? ctx.suspend() : ctx.resume();
      }
      controls();
    });
    function draw(data) {
      const g = $("wave").getContext("2d");
      g.clearRect(0, 0, 800, 84);
      for (let j = 0; j < 100; j++) {
        let amp = 0;
        if (data) {
          let k = Math.floor((j * data.length) / 100);
          for (let i = k; i < k + data.length / 100; i += 6)
            amp = Math.max(amp, Math.abs(data[i] || 0) / 32768);
        }
        const h = data
          ? 4 + amp * 79
          : 5 +
            Math.pow(Math.sin(j * 0.1), 2) * (16 + 40 * Math.cos(j * 1.3) ** 2);
        g.fillStyle = data ? "#95eecb" : "#78aca0";
        g.fillRect(j * 8, 42 - h / 2, 4, h);
      }
    }
    draw();
    bind("read", async () => {
      halt();
      task = new AbortController();
      const signal = task.signal;
      active = true;
      $("read").disabled = true;
      chunks = [];
      controls();
      $("save").hidden = true;
      URL.revokeObjectURL(url);
      let seconds = 0;
      const speed = +$("speed").value;
      draw();
      say("time", "0:00");
      try {
        ctx ??= new AudioContext();
        await ctx.resume();
        const parts = await post("preview", { text: $("text").value }, signal);
        const start = Date.now();
        for (let i = 0; i < parts.length; i++) {
          const [lang, line, pause] = parts[i];
          const eta = i
            ? " · ~" +
              Math.round(
                ((Date.now() - start) / 1000 / i) * (parts.length - i),
              ) +
              "s left"
            : " · Preparing voice · First use can take a few minutes";
          say(
            "status",
            (lang === "my" ? "Burmese" : "Tedim") +
              " · " +
              (i + 1) +
              " / " +
              parts.length +
              eta +
              " · " +
              line.slice(0, 42),
          );
          const pcm = await post("speak", { lang, line, speed }, signal);
          if (signal.aborted) return;
          const block = new Int16Array(
            pcm.length + (i + 1 < parts.length ? Math.round(16000 * pause) : 0),
          );
          block.set(pcm);
          chunks.push(block);
          schedule(block);
          draw(pcm);
          seconds += block.length / 16000;
          say(
            "time",
            Math.floor(seconds / 60) +
              ":" +
              String(Math.floor(seconds % 60)).padStart(2, "0"),
          );
        }
        say(
          "status",
          "Ready · " +
            parts.length +
            " phrases · Download the full WAV or replay.",
        );
      } catch (e) {
        if (!signal.aborted) say("status", e.message);
      } finally {
        if (chunks.length) {
          url = URL.createObjectURL(wav(chunks));
          $("save").href = url;
          $("save").hidden = false;
          say("save", signal.aborted ? "↓ Partial" : "↓ WAV");
        }
        active = false;
        $("read").disabled = false;
        controls();
      }
    });
    let recorder, input, clipUrl, cancel, micTimer;
    function selectAudio(blob) {
      input = blob;
      URL.revokeObjectURL(clipUrl);
      $("listen").src = clipUrl = URL.createObjectURL(blob);
      $("listen").hidden = false;
      $("transcribe").disabled = false;
      say(
        "message",
        "Ready · Transcribe sends this clip to the speech server.",
      );
    }
    $("file").onchange = (e) => {
      if (e.target.files[0]) selectAudio(e.target.files[0]);
    };
    bind("mic", async () => {
      if (recorder?.state === "recording") {
        recorder.stop();
        return;
      }
      let stream;
      try {
        stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        if (host.hidden || $("stt").hidden || recorder?.state === "recording") {
          stream.getTracks().forEach((t) => t.stop());
          return;
        }
        recorder = new MediaRecorder(stream);
        const startedAt = performance.now();
        const audio = [];
        recorder.ondataavailable = (e) => audio.push(e.data);
        recorder.onstop = () => {
          clearTimeout(micTimer);
          stream.getTracks().forEach((t) => t.stop());
          const recording = new Blob(audio, { type: recorder.mimeType });
          if (recording.size && performance.now() - startedAt >= 250 && !host.hidden && !$("stt").hidden) {
            selectAudio(recording);
          } else {
            $("transcribe").disabled = !input;
            say("message", "Recording cancelled or too short. Previous selection kept.");
          }
          say("mic", "● Record");
          $("file").disabled = false;
        };
        recorder.start();
        micTimer = setTimeout(() => recorder.stop(), 600000);
        $("transcribe").disabled = $("file").disabled = true;
        say("mic", "■ Finish");
        say("message", "Recording… Click Finish when done.");
      } catch (e) {
        stream?.getTracks().forEach((t) => t.stop());
        say("message", "Check microphone permission in your browser.");
      }
    });
    bind("cancel", () => cancel?.abort());
    bind("transcribe", async () => {
      cancel = new AbortController();
      const signal = cancel.signal;
      for (const id of ["file", "mic", "transcribe"]) $(id).disabled = true;
      $("cancel").disabled = false;
      try {
        say("message", "Preparing audio…");
        if (input.size > 120000000) throw Error("Choose a file under 120 MB.");
        const offline = new OfflineAudioContext(1, 1, 16000);
        const audio = await offline.decodeAudioData(await input.arrayBuffer());
        if (audio.duration > 600 || audio.duration < 0.2)
          throw Error("Choose a clip between 0.2 seconds and 10 minutes.");
        const pcm = new Int16Array(audio.length);
        for (let c = 0; c < audio.numberOfChannels; c++) {
          const channel = audio.getChannelData(c);
          for (let i = 0; i < pcm.length; i++)
            pcm[i] +=
              (Math.max(-1, Math.min(1, channel[i])) * 32766) /
              audio.numberOfChannels;
        }
        const lines = [];
        for (let i = 0; i < pcm.length;) {
          let end = Math.min(pcm.length, i + 384000);
          if (end < pcm.length && pcm.length - end < 16000) end = pcm.length;
          else if (end < pcm.length) {
            let best = Infinity,
              cut = end;
            for (let j = end - 64000; j < end; j += 800) {
              let power = 0;
              for (let k = j; k < j + 800; k++) power += Math.abs(pcm[k]);
              if (power < best) {
                best = power;
                cut = j + 400;
              }
            }
            end = cut;
          }
          say(
            "message",
            "Transcribing " +
              Math.round(i / 16000) +
              "–" +
              Math.round(end / 16000) +
              " s · Processing speech on server",
          );
          lines.push((await post("listen", pcm.slice(i, end), signal)).text);
          i = end;
          $("transcript").value = lines.join(" ").trim();
        }
        say(
          "message",
          $("transcript").value
            ? "Done · Review the transcript before using it."
            : "No speech detected. Try a clearer recording.",
        );
      } catch (e) {
        say("message", signal.aborted ? "Cancelled." : e.message);
      } finally {
        for (const id of ["file", "mic", "transcribe"]) $(id).disabled = false;
        $("cancel").disabled = true;
      }
    });
    bind("send", () => {
      if (
        $("transcript").value &&
        (!$("text").value || confirm("Replace the reader text?"))
      ) {
        $("text").value = $("transcript").value;
        count();
        tab("tts");
      }
    });
    bind("export", () => {
      const a = document.createElement("a");
      a.href = URL.createObjectURL(
        new Blob([$("transcript").value], { type: "text/plain" }),
      );
      a.download = "Tedim-transcript.txt";
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 5000);
    });
    async function load() {
      say("info", "Loading community recordings…");
      try {
        const r = await fetch("/api/studio/samples");
        if (!r.ok) throw Error();
        rows = await r.json();
        render();
      } catch {
        say(
          "info",
          "Could not load recordings. Check your connection and reopen this tab.",
        );
      }
    }
    function render() {
      const list = rows.filter((r) =>
        r.text.toLowerCase().includes($("search").value.toLowerCase()),
      );
      say("info", list.length + " recordings · Select a transcript to play");
      $("results").replaceChildren();
      for (const row of list) {
        const b = document.createElement("button");
        b.textContent = row.id + 1 + "   ·   " + row.text;
        b.onclick = () => {
          root.querySelector("#results .active")?.classList.remove("active");
          b.classList.add("active");
          $("clip").src = "/api/studio/samples/" + row.id;
          $("clip").play();
          say("info", row.info);
        };
        $("results").append(b);
      }
    }
    $("search").oninput = render;

    function endRecording() {
      if (recorder?.state === "recording") recorder.stop();
    }
    function leave() {
      endRecording();
      cancel?.abort();
      $("clip").pause();
      $("listen").pause();
      if (active || sources.length) $("stop").click();
    }
    new MutationObserver(() => {
      if (host.hidden) leave();
    }).observe(host, { attributes: true, attributeFilter: ["hidden"] });
    window.addEventListener("pagehide", leave);
    document.addEventListener("visibilitychange", () => {
      if (document.hidden) endRecording();
    });
  }
})();
