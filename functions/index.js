const { onDocumentCreated } = require("firebase-functions/v2/firestore");
const { setGlobalOptions } = require("firebase-functions/v2");
const admin = require("firebase-admin");

admin.initializeApp();
const db = admin.firestore();

setGlobalOptions({ region: "asia-southeast1", maxInstances: 10 });

function cleanName(n) {
  const s = String(n || "").trim();
  if (!s) return "Someone";
  if (s.includes("@")) return s.split("@")[0];
  return s;
}

// Pang-billion user: doc ID lang na email, isang basa lang. Walang where("username"==)
async function getTokensByEmail(email) {
  const em = String(email || "").toLowerCase().trim();
  if (!em) return { fcmToken: null, oneSignalId: null };
  try {
    const snap = await db.doc(`users/${em}`).get();
    if (!snap.exists) return { fcmToken: null, oneSignalId: null };
    const d = snap.data() || {};
    return {
      fcmToken: d.fcmToken || null,
      oneSignalId: d.oneSignalId || d.oneSignalPlayerId || null,
    };
  } catch (e) {
    console.log("getTokens error", e);
    return { fcmToken: null, oneSignalId: null };
  }
}

async function sendOneSignalPush(oneSignalId, title, body, data) {
  if (!oneSignalId) return false;
  const d = data || {};
  const rawType = String(d.type || "").toLowerCase();
  const callType = String(d.callType || d.call_type || "").toLowerCase();
  const type = rawType === "call" ? callType : (rawType === "chat" ? "message" : rawType);
  if (!["audio", "video", "message", "cancel"].includes(type)) {
    console.log("Unsupported push type:", rawType, callType);
    return false;
  }
  const payload = {
    pid: String(oneSignalId),
    type,
    name: String(d.fromName || title || "WAPCHAT"),
    text: String(body || ""),
    from: String(d.from || ""),
  };
  if (d.callId) payload.callId = String(d.callId);
  if (d.messageId) {
    payload.eventId = String(d.messageId);
    payload.messageId = String(d.messageId);
  }
  try {
    const response = await fetch("https://wapchat-notify.rolandersonatkinson31.workers.dev", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const result = await response.text();
    if (!response.ok) {
      console.log("WAPCHAT push Worker error", response.status, result);
      return false;
    }
    console.log("WAPCHAT push Worker accepted:", type, result);
    return true;
  } catch (e) {
    console.log("WAPCHAT push Worker failed:", e);
    return false;
  }
}

// ============ TAWAG - kahit naka-close ============
exports.sendCallNotification = onDocumentCreated("calls/{callId}", async (event) => {
  try {
    const snap = event.data;
    if (!snap) return null;
    const call = snap.data() || {};
    if (call.status !== "calling" && call.status !== "ringing") return null;

    const toEmail = String(call.to || "").toLowerCase().trim();
    if (!toEmail) {
      console.log("WALANG toEmail");
      return null;
    }
    const fromName = cleanName(call.fromName || call.callerName || call.from);
    const callId = event.params.callId;
    const callType = String(call.type || call.callType || "audio");
    const { fcmToken, oneSignalId } = await getTokensByEmail(toEmail);
    if (!fcmToken && !oneSignalId) {
      console.log("WALANG TOKEN PARA KAY:", toEmail);
      return null;
    }

    const title = "WAPCHAT - May Tumatawag!";
    const body = `${fromName} is calling you!`;
    const data = {
      type: "call",
      callId: String(callId),
      from: String(call.from || ""),
      fromName: String(fromName),
      to: String(toEmail),
      callType: callType,
      call_type: callType,
      video: String(callType !== "audio"),
    };

    // One authoritative background delivery path: Cloudflare Worker -> OneSignal.
    // FCM remains the fallback only when this account has no OneSignal subscription.
    if (oneSignalId) {
      const sent = await sendOneSignalPush(oneSignalId, title, body, data);
      if (!sent) console.log("CALL PUSH FAILED FOR:", toEmail);
    } else if (fcmToken) {
      await admin.messaging().send({
        token: fcmToken,
        notification: { title, body },
        data: Object.fromEntries(Object.entries(data).map(([k, v]) => [k, String(v)])),
        android: { priority: "high", ttl: 60000, notification: { channelId: "wapchat_calls", sound: "default" } },
        apns: {
          headers: { "apns-priority": "10" },
          payload: { aps: { sound: "default", alert: { title, body } } },
        },
      });
    }

    console.log("NASEND NA TAWAG KAY:", toEmail);
    return null;
  } catch (e) {
    console.log("ERROR CALL:", e);
    return null;
  }
});

// ============ CHAT - kahit naka-close ============
// Hinihintay: chats/{chatId}/messages/{messageId} na may from, to, text
exports.sendChatNotification = onDocumentCreated("chats/{chatId}/messages/{messageId}", async (event) => {
  try {
    const snap = event.data;
    if (!snap) return null;
    const msg = snap.data() || {};
    const toEmail = String(msg.to || "").toLowerCase().trim();
    if (!toEmail) return null;
    // Huwag mag-notify sa sarili
    if (String(msg.from || "").toLowerCase() === toEmail) return null;

    const fromName = cleanName(msg.fromName || msg.senderName || msg.from);
    const { fcmToken, oneSignalId } = await getTokensByEmail(toEmail);
    if (!fcmToken && !oneSignalId) return null;

    const text = String(msg.text || msg.message || "").trim();
    const title = `WAPCHAT - ${fromName}`;
    const body = text ? text.slice(0, 100) : "Sent you a message";
    const data = {
      type: "chat",
      chatId: String(event.params.chatId),
      messageId: String(event.params.messageId),
      from: String(msg.from || ""),
      fromName: String(fromName),
      to: String(toEmail),
    };

    // One authoritative background delivery path: Cloudflare Worker -> OneSignal.
    // FCM remains the fallback only when this account has no OneSignal subscription.
    if (oneSignalId) {
      const sent = await sendOneSignalPush(oneSignalId, title, body, data);
      if (!sent) console.log("CHAT PUSH FAILED FOR:", toEmail, event.params.messageId);
    } else if (fcmToken) {
      await admin.messaging().send({
        token: fcmToken,
        notification: { title, body },
        data: Object.fromEntries(Object.entries(data).map(([k, v]) => [k, String(v)])),
        android: { priority: "high", notification: { channelId: "wapchat_messages", sound: "default" } },
        apns: {
          headers: { "apns-priority": "10" },
          payload: { aps: { sound: "default", alert: { title, body } } },
        },
      });
    }
    return null;
  } catch (e) {
    console.log("ERROR CHAT:", e);
    return null;
  }
});
