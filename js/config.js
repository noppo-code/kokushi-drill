// Firebase の設定です。Firebaseコンソールで「アプリを登録」したときに表示される firebaseConfig を入れます。
// apiKey などはページに書いて使う前提の値で、パスワードではありません。データはデータベースのルール（firestore.rules）で守ります。
window.KOKUSHI_CONFIG = {
  firebase: {
    apiKey: "YOUR_API_KEY",
    authDomain: "igaku-kokushi-drill.firebaseapp.com",
    projectId: "igaku-kokushi-drill",
    storageBucket: "igaku-kokushi-drill.firebasestorage.app",
    messagingSenderId: "YOUR_SENDER_ID",
    appId: "YOUR_APP_ID"
  }
};
