// Firebase の設定です。Firebaseコンソールで「アプリを登録」したときに表示される firebaseConfig を入れます。
// apiKey などはページに書いて使う前提の値で、パスワードではありません。データはデータベースのルール（firestore.rules）で守ります。
window.KOKUSHI_CONFIG = {
  firebase: {
    apiKey: "AIzaSyB1ncEgXLzEz9VmdBHo-uI9rmZifENGHmM",
    authDomain: "igaku-kokushi-drill.firebaseapp.com",
    projectId: "igaku-kokushi-drill",
    storageBucket: "igaku-kokushi-drill.firebasestorage.app",
    messagingSenderId: "1049707922885",
    appId: "1:1049707922885:web:a9a228dc7336c6df14b7ac"
  }
};
