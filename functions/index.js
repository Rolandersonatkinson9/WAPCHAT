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
  const key = process.env.ONESIGNAL_REST_KEY || "";
  const appId = process.env.ONESIGNAL_APP_ID || "7c1135cb-eefb-4fd5-9eb5-21ae74e09b9b";
  if (!oneSignalId || !key) return false;
  try {
    const auth = key.startsWith("os_v2_") ? `Key ${key}` : `Basic ${key}`;
    const response = await fetch("https://api.onesignal.com/notifications", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: auth,
      },
      body: JSON.stringify({
        app_id: appId,
        target_channel: "push",
        include_subscription_ids: [String(oneSignalId)],
        headings: { en: title },
        contents: { en: body },
        data: data || {},
        android_sound: "default",
        ios_sound: "default",
      }),
    });
    if (!response.ok) {
      console.log("OneSignal HTTP error", response.status, await response.text());
      return false;
    }
    return true;
  } catch (e) {
    console.log("OneSignal error", e);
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

    if (fcmToken) {
      await admin.messaging().send({
        token: fcmToken,
        notification: { title, body },
        data,
        android: { priority: "high", ttl: 60000 },
        apns: {
          headers: { "apns-priority": "10" },
          payload: { aps: { sound: "default", contentAvailable: true, alert: { title, body } } },
        },
      });
    }
    const sentByOneSignal = oneSignalId
      ? await sendOneSignalPush(oneSignalId, title, body, data)
      : false;
    // Use FCM only when OneSignal is unavailable or rejects the request.
    if (!sentByOneSignal && fcmToken) {
      await admin.messaging().send({
        token: fcmToken,
        notification: { title, body },
        data,
        android: { priority: "high" },
        apns: {
          headers: { "apns-priority": "10" },
          payload: { aps: { sound: "default", contentAvailable: true, alert: { title, body } } },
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

    if (fcmToken) {
      await admin.messaging().send({
        token: fcmToken,
        notification: { title, body },
        data,
        android: { priority: "high" },
        apns: {
          headers: { "apns-priority": "10" },
          payload: { aps: { sound: "default", contentAvailable: true, alert: { title, body } } },
        },
      });
    }
    if (oneSignalId) await sendOneSignalPush(oneSignalId, title, body, data);
    return null;
  } catch (e) {
    console.log("ERROR CHAT:", e);
    return null;
  }
});
