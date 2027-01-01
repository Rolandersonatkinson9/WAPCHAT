importScripts('https://www.gstatic.com/firebasejs/10.12.2/firebase-app-compat.js');
importScripts('https://www.gstatic.com/firebasejs/10.12.2/firebase-messaging-compat.js');

firebase.initializeApp({
  apiKey: "AIzaSyDc2Yx3c3MtujTck2_lHHUqV0vrbgu6sZY",
  authDomain: "wapchat-f6126.firebaseapp.com",
  projectId: "wapchat-f6126",
  storageBucket: "wapchat-f6126.firebasestorage.app",
  messagingSenderId: "257085623528",
  appId: "1:257085623528:web:8f7c3e27eaabeec19bcd5d"
});

const messaging = firebase.messaging();

messaging.onBackgroundMessage(async (payload) => {
  const data = payload.data || {};
  let type = String(data.type || "").toLowerCase();
  if (type === "call") type = String(data.callType || data.call_type || "").toLowerCase();

  if (type === "cancel") {
    const callTag = "wapchat-call-" + String(data.callId || "");
    const notifications = await self.registration.getNotifications({ tag: callTag });
    notifications.forEach(n => n.close());
    return;
  }

  const isCall = type === "audio" || type === "video";
  const isChat = type === "chat" || type === "message";
  if (!isCall && !isChat) return;
  if (isCall && !String(data.callId || "")) return;

  const title = data.title || payload.notification?.title ||
    (isCall ? "WAPCHAT - May Tumatawag!" : "WAPCHAT - " + (data.fromName || "New Message"));
  const body = data.body || payload.notification?.body ||
    (isCall ? (data.fromName || "Someone") + " is calling you!" : "Sent you a message");
  const tag = isCall ? "wapchat-call-" + data.callId :
    "wapchat-chat-" + (data.chatId || data.from || "x");
  const url = isCall
    ? "/?callId=" + encodeURIComponent(data.callId) + "&from=" + encodeURIComponent(data.from || "") + "&callType=" + encodeURIComponent(type)
    : "/?chat=" + encodeURIComponent(data.from || "");

  await self.registration.showNotification(title, {
    body,
    icon: "/wapchat_icon.png",
    badge: "/wapchat_icon.png",
    vibrate: isCall ? [500, 300, 500, 300, 500] : [200, 100, 200],
    tag,
    renotify: false,
    requireInteraction: isCall,
    data: { callId: data.callId || "", from: data.from || "", fromName: data.fromName || "",
      callType: isCall ? type : "", chatId: data.chatId || "", type, url }
  });
});

self.addEventListener('notificationclick', (event) => {
  event.notification.close();
  const d = event.notification.data || {};
  const url = d.url || "/";
  event.waitUntil(
    clients.matchAll({ type: 'window', includeUncontrolled: true }).then((clientList) => {
      for (const client of clientList) {
        if ('focus' in client) {
          try { client.postMessage({ type: "WAPCHAT_OPEN", data: d }); } catch (e) {}
          return client.focus();
        }
      }
      if (clients.openWindow) return clients.openWindow(url);
    })
  );
});
