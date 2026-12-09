// 固定演示数据。此模块不访问 Steam 或模型服务。
const steamSenseDemo = (() => {
  const reference = '女神异闻录 5 皇家版（P5R）';
  const games = [
    { appid: 1, name: reference, aliases: 'persona 5 p5r 皇家版', focus: '回合制战斗、日程管理和角色关系结合。' },
    { appid: 2, name: '女神异闻录 3 Reload', aliases: 'persona 3 p3r reload', focus: '回合制战斗与日程安排，保留相近的同伴培养体验。' },
    { appid: 3, name: '暗喻幻想：ReFantazio', aliases: 'metaphor refantazio', focus: '把回合制和日程规划放进奇幻旅程，题材与校园日常不同。' }
  ];

  function report(title, body) {
    return '<section class="card"><p class="rec-score">离线样例 · 固定演示数据</p><h2>' +
      title + '</h2>' + body + '</section>';
  }

  function request(path) {
    const url = new URL(path, 'https://steamsense.invalid');
    const id = (key) => games.find(game => String(game.appid) === url.searchParams.get(key));
    if (url.pathname === '/api/search') {
      const query = (url.searchParams.get('q') || '').trim().toLowerCase();
      return new Response(JSON.stringify(games.filter(game => query && (game.name + ' ' + game.aliases).toLowerCase().includes(query))));
    }
    if (url.pathname === '/api/recommend') {
      return new Response(JSON.stringify({
        preferences: { '参考基准': reference, '偏好': '剧情 JRPG · 回合制 · 日程管理' },
        recommendations: [
          { name: games[1].name, score: 92, reason: games[1].focus, price: '样例无实时售价' },
          { name: games[2].name, score: 86, reason: games[2].focus, price: '样例无实时售价' }
        ]
      }));
    }
    if (url.pathname === '/api/report') {
      const game = id('appid');
      if (game) return new Response(report(game.name, '<p>' + game.focus + '</p><p>讨论维度 · 叙事、队伍养成、战斗节奏</p>'));
    }
    if (url.pathname === '/api/compare-report') {
      const first = id('appid1');
      const second = id('appid2');
      if (first && second && first !== second) {
        const entries = [first, second].map(game => '<li><strong>' + game.name + '</strong><p>' + game.focus + '</p></li>');
        return new Response(report('双游戏对比', '<ul>' + entries.join('') + '</ul>'));
      }
    }
    return new Response('样例中没有这项数据', {status: 404});
  }

  return {games, request};
})();
