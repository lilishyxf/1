# Real Chinese Video RAG Test Report

Video: `Agent 的下个形态是什么？Marvis 给出了一个答案.mp4`
Video size: `20026568` bytes
Whisper model: `base`
Embedding model: `BAAI/bge-small-zh-v1.5`
Chroma dir: `./chroma_real_video_norm_test_db_v2`
Transcript chars: `1893`
Chunks written: `5`
ASR corrections: `4`

## ASR Corrections

| Original | Normalized | Count |
| --- | --- | ---: |
| Cloud Code | Claude Code | 1 |
| Manders | Marvis | 1 |
| Marways | Marvis | 7 |
| AZN | Agent | 5 |

## Retrieval

| Question | Top Score | Source Match | Preview |
| --- | ---: | --- | --- |
| 这个视频认为 Agent 的下个形态是什么？ | 0.7103 | True | Agent早就不陌生了,不过它的下个形态是什么呢?但准从名字上看,其实我们人员划分了这么三个阶段。第一阶段就是自Marvis开始,往后的Claude Code、Codex以及国内的Wordbody tree等等,都可以成为纯Agent的形态。后来呢,OpenClaude,小龙虾开始形起,掀起了一股龙虾热,各种Claude产品层住不穷,可以成为给Agent的套了一层漂亮外衣的Claude带。但Claude的产品我觉得吧,始终有个问题,就是它的主角是Agent的。所有的包装就是为 |
| Marvis 的本地知识库有什么作用？ | 0.5942 | True | 当然,有这种彻底的歌星可能还十分遥远,不过我最近看到了一款产品体现的这一趋势,统讯的Marvis。打开它之后,除了常用的Agent对话、定身物、技能广场外,还有个变化还是挺有特色的,就是本地知识库,在这里呢,你可以看到所有的应用软件,可以打开现在查看,Windows上有这个试图还是挺实用的,也可以留在自己的电脑,常用的对文件的操作都支持,不用再切出这个应用了。由于呢,还建立了所以,所以这里的搜索速度也会非常快。而且它还专门建立了文档和图户,两个专门的Type,在获得你的授权后 |
| 为什么作者认为 Claude 类型产品仍然以 Agent 为主角？ | 0.6166 | True | Agent早就不陌生了,不过它的下个形态是什么呢?但准从名字上看,其实我们人员划分了这么三个阶段。第一阶段就是自Marvis开始,往后的Claude Code、Codex以及国内的Wordbody tree等等,都可以成为纯Agent的形态。后来呢,OpenClaude,小龙虾开始形起,掀起了一股龙虾热,各种Claude产品层住不穷,可以成为给Agent的套了一层漂亮外衣的Claude带。但Claude的产品我觉得吧,始终有个问题,就是它的主角是Agent的。所有的包装就是为 |
| 搜索 Transformer 图片的例子说明了什么？ | 0.5691 | True | 这时候就可以用到刚刚说的Marvis支持库,比如这里可以看到所有散落在各处的论文。这里,有所有图片,用大模型理解分类的整理结果,还可以直接用自然远描述的方法来搜图,比如说搜Transformer。你看,一下就定位到了Transformer之上加过图,而图片的名字中是不包含Transformer这个信息的。我也可以直接在聊天光中,让它根据电脑中的文档做伤下文信息,整个电脑就是个大支持库。比如说有过有趣的实验,就让它根据我的电脑判断下我是什么的人,大家也可以试一试,由于这是我后对 |