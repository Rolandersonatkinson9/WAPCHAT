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

messaging.onBackgroundMessage((payload) => {
  console.log('[WAPCHAT] Background message!', payload);
  const data = payload.data || {};
  const type = String(data.type || "chat");

  let title = payload.notification?.title || "WAPCHAT";
  let body = payload.notification?.body || "May bago kang message";
  let tag = "wapchat-chat";
  let url = "/";

  if (type === "call") {
    // Galing sa functions/index.js na sendCallNotification
    title = payload.notification?.title || "WAPCHAT - May Tumatawag!";
    body = payload.notification?.body || ((data.fromName ? data.fromName + " is calling you!" : "May tumatawag sayo! Buksan mo WAPCHAT!"));
    tag = "wapchat-call";
    url = "/?callId=" + encodeURIComponent(data.callId || "") + "&from=" + encodeURIComponent(data.from || "") + "&callType=" + encodeURIComponent(data.callType || "audio");
  } else {
    // Galing sa functions/index.js na sendChatNotification
    title = payload.notification?.title || ("WAPCHAT - " + (data.fromName || "New Message"));
    body = payload.notification?.body || "Sent you a message";
    tag = "wapchat-chat-" + (data.chatId || "x");
    url = "/?chat=" + encodeURIComponent(data.from || "");
  }

  const options = {
    body: body,
    icon: "/wapchat_icon.png",
    badge: "/wapchat_icon.png",
    vibrate: type === "call" ? [500, 300, 500, 300, 500] : [200, 100, 200],
    tag: tag,
    renotify: true,
    requireInteraction: type === "call",
    data: {
      callId: data.callId || "",
      from: data.from || "",
      fromName: data.fromName || "",
      callType: data.callType || "audio",
      chatId: data.chatId || "",
      type: type,
      url: url
    }
  };
  self.registration.showNotification(title, options);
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
