importScripts('https://www.gstatic.com/firebasejs/10.12.2/firebase-app-compat.js');
importScripts('https://www.gstatic.com/firebasejs/10.12.2/firebase-messaging-compat.js');

firebase.initializeApp({
  apiKey: "AIzaSyDc2Yx3c3MtujTok2_1H4UqQVvrbug6sZY",
  authDomain: "wapchat-f6126.firebaseapp.com",
  projectId: "wapchat-f6126",
  storageBucket: "wapchat-f6126.firebasestorage.app",
  messagingSenderId: "257085623528",
  appId: "1:257085623528:web:87c3e27eaabeec19bcd5d"
});

const messaging = firebase.messaging();

messaging.onBackgroundMessage((payload) => {
  console.log('[WAPCHAT] Background message!', payload);
  const title = payload.notification?.title || 'WAPCHAT - May Tumatawag!';
  const options = {
    body: payload.notification?.body || 'May tumatawag sayo! Buksan mo WAPCHAT!',
    icon: 'https://wapchat-f6126.firebaseapp.com/icon.png',
    vibrate: [500, 300, 500, 300, 500],
    tag: 'wapchat-call'
  };
  self.registration.showNotification(title, options);
});
