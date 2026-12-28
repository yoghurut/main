const API_KEY = '발급받은_유튜브_API_키';
const KEYWORD = '파이썬 자동화'; // 원하는 키워드
const MAX_RESULTS = 12;

async function fetchVideos() {
  const url = `https://googleapis.com{encodeURIComponent(KEYWORD)}&type=video&order=date&maxResults=${MAX_RESULTS}&key=${API_KEY}`;
  
  const response = await fetch(url);
  const data = await response.json();
  
  // 받아온 영상 목록 출력
  data.items.forEach(item => {
    const videoId = item.id.videoId;
    const title = item.snippet.title;
    const thumbnail = item.snippet.thumbnails.medium.url;
    console.log({ title, videoId, thumbnail });
    // 이곳에 HTML DOM을 생성해 화면에 카드를 추가하는 코드 작성
  });
}

fetchVideos();
