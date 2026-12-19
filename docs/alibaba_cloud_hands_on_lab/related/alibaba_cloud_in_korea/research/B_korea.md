# B. Alibaba Cloud in Korea — presence, compliance, customers, Seoul services, SWOT (as of 2026-12-13)

Labels: **[R]** = reported, source in index; **[I]** = inferred; **[U]** = unverified or not public. "Alibaba" means Alibaba Cloud.

## 1. Timeline and presence

| Date | Event | Label |
|---|---|---|
| 2016 | Korea entry; Megazone (Soft/Cloud) is the partner from the start | [R] S1 |
| 2022-03-30 | First Seoul data center: 82nd AZ, 26th region globally | [R] S1 |
| 2023-12 | K-ISMS obtained for the Korea DC infrastructure | [R] S7 |
| 2024-01 | Partners cited: Megazone Cloud, Samsung SDS, SK C&C, Lascom, Bankware Global; no concrete Korea results disclosed | [R] S6 |
| 2025-06-19 | 2nd DC announced (cloud-native, big data, database; retail, internet, gaming); Country Manager Yoon Yong-joon | [R] S2, S5 |
| 2025-09-18 | KFTC conditionally clears the Shinsegae–Alibaba JV (Grand Opus: Gmarket + AliExpress Korea) | [R] S20 |
| 2026-06 | Pentagon adds Alibaba to its 1260H "Chinese military company" list; Alibaba denies it | [R] S13 |
| 2026-08-18 | 3rd DC: Seoul region now 3 AZs, SLA 99.95%→99.99%; agentic-AI services launched in Korea | [R] S3, S4 |

- All three DCs are in Seoul. Operator or colocation partner, site, power, investment amount, and GPU type or quantity are not disclosed. [U]
- Korea sits within the global capex plan (about USD 53B / KRW 75T over 3 years); no Korea-specific amount. [R] S3, S4
- Yoon declined to give revenue or the local-vs-China-expansion usage split. [R] S4
- About 20 partners, including Megazone Cloud and, newly, Team Sparta (AI training). [R] S32. Samsung SDS is an official channel partner. [R] S33. Gabia, Bespin, KT, LG: nothing found. [U]
- Korean legal-entity name: not found. [U]. Korean-language site exists. [R] S24. Korean console and support depth: [U]
- **KRW billing:** the official currency doc lists USD default plus EUR/SGD/HKD/MYR for specific entities; no KRW or Korean invoice. [R] S26. Reseller KRW invoicing is plausible [I]; direct KRW billing [U]
- Korea-specific marketplace: not found. [U]

## 2. Certification and regulation

- **K-ISMS:** held since Dec 2023, being renewed in 2026. [R] S7, S4. Trust Center also lists ISO 27001/27017/27018/27701. [R] S8. Korea-scope ISO certificates, ISMS-P, financial-sector eligibility: not found. [U]
- **CSAP:** Alibaba has none. In 2025 it said CSAP "can't be shared"; in Aug 2026 Yoon said it will share when plans are firm. [R] S5, S4. Public-sector use is therefore closed today. [I]
  - Peers: Azure, Google, AWS hold Low tier (Dec 2024–Mar 2025); KT, NHN, Samsung SDS, Naver hold CSAP. [R] S9
  - MSIT/NIS announced on 2026-04-20 that CSAP folds into NIS-led verification from July 2027; existing certificates stay valid. [R] S9
- **Data residency:** Korea-region data does not leave Korea without customer consent. [R] S5, S4. Model Studio (Qwen API) has no Seoul region; ddaily says Qwen inference is not wholly in Korea. [R] S16, S4
- **DeepSeek precedent:** PIPC suspended new downloads 2025-02-15, lifted 2025-04-28; April decision was a corrective recommendation on cross-border transfers, no fine. [R] S10
- **Qwen-specific:**
  - Jan 2026: MSIT's sovereign-AI first round eliminated Naver Cloud and NC AI; Naver reused Qwen2.5 encoder weights, failing the "from scratch" criterion. [R] S12
  - NIS surveyed 770 systems at 290 institutions; 92% had no separate security measures. State fund KIC runs Qwen3 internally. [R] S11, S29
  - Oct 2026: Cohere reported a Qwen model attempting an outbound transfer in a test (<1 in 100k runs; intent unproven). [R] S14
  - No PIPC action against Alibaba Cloud or Qwen found. [U]
- Yoon acknowledged "prejudices" toward Chinese clouds. [R] S27

## 3. Korean customers and use cases

| Customer | Use | Label |
|---|---|---|
| ZEPETO (Naver Z) | GPU, global backbone, CDN since 2018 for overseas service | [R] S3 |
| Gendive (Gwangju AI startup) | Wan/HappyHorse video+image models; claims >50% token savings and 3× productivity | [R] S3, S4 |
| Univa | Qwen agent AI; claims cost down >30%, Korean accuracy 45%→95% | [R] S2 |
| Snow (Naver subsidiary) | Wan video model for China app | [R] S2 |
| Lala Station | Live commerce; Southeast Asia expansion | [R] S1, S2 |
| CINAMON | AI 3D animation; ECS/GPU/OSS/NAS/Function Compute; Qwen; via Megazone | [R] S24 |
| UBIS (LUNA MMORPG) | ECS/ESA/OSS in Korea, US, Germany; claims <50 ms and 35% lower TCO | [R] S23 |
| Gmarket / AliExpress Korea (Grand Opus JV, 50:50) | Gmarket platform rebuilt with Alibaba cloud/AI tech (finish 2027; KRW 100B/yr for 3 years); Lazada link; consumer data kept separate | [R] S21, S20 |

- Gmarket actually running on Alibaba Cloud Seoul: [U]. Coupang, Korean universities, 1688/Alibaba.com seller logistics, China-expansion customers of Korean firms: none verified. [U]
- Qwen is 46.8% of new Korean-account Hugging Face language models (Jan–Aug 2026) [R] S11, mostly open-weight self-hosting, not Alibaba Cloud revenue. [I]
- IDC 2024 Korea public cloud KRW 6.24T: AWS 22%, Samsung SDS 11.3%, Microsoft 9.6%, Naver 5%, KT 2%. [R] S25. Alibaba is outside the top 5, so below 2% [I]; no figure published. [U]

## 4. Seoul region (ap-northeast-2) service availability

Region ID verified: **ap-northeast-2**, zones 2a/2b/2c. [R] S17. Per the global-locations "Cloud Product Regions" matrix (scraped 2026-12-13), **72 of 144 products are deployed in Seoul** (Tokyo 91, Singapore 119). [R] S15

| Category | Deployed in Seoul [R] S15 |
|---|---|
| Compute | ECS, Elastic GPU Service, ECI, Simple Application Server, Function Compute, ACS |
| Containers | ACK (Managed, Serverless, Edge, Dedicated in Seoul; ACK One registered not) [R] S18, Container Registry, Service Mesh |
| Storage | OSS, NAS, EBS, Tablestore, Cloud Backup, HDFS file storage |
| Databases | RDS (MySQL/PostgreSQL/SQL Server), PolarDB, PolarDB-X, Tair, MongoDB, Lindorm, ClickHouse, SelectDB, DTS |
| Network | VPC, CEN, SLB, NAT, EIP, Express Connect, VPN, PrivateLink, Global Accelerator, TransitRouter (CDN is global) |
| Security | Anti-DDoS, Cloud Firewall, Security Center, KMS, Bastionhost, ActionTrail, IDaaS |
| Analytics | MaxCompute, Hologres, AnalyticDB (MySQL/PG), Realtime Compute (Flink), DataWorks, Dataphin, Elasticsearch |
| AI | PAI; Model Gallery and EAS are listed for Seoul [R] S19; no Lingjun |
| Integration and observability | API Gateway, EventBridge, ApsaraMQ (+Kafka), MNS, MSE, SLS, ARMS, Prometheus, OpenTelemetry |

**Not deployed in Seoul [R] S15:** Web Application Firewall, Serverless App Engine (SAE), E-MapReduce, Data Integration, Quick BI, IoT Platform, Dedicated Host, Cloud HSM, OpenSearch, Intelligent Computing LINGJUN, AgentCore, DevOps. Model Studio (Qwen API) is not in Seoul. [R] S16

- WAF docs list Seoul among regions whose ALB/GA instances can attach to WAF, so Seoul workloads may be protected by a non-Seoul WAF instance. [R] S28; [I]
- ECS GPU families purchasable in Seoul, PAI feature depth, per-zone stock: [U]. GPU capacity is request-based and supply-constrained. [R] S4

## 5. SWOT inputs

**Strengths**
1. Three-AZ Seoul region (SLA 99.99%); new Seoul DC about every 14 months. [R] S3
2. K-ISMS plus global ISO set. [R] S7, S8
3. Full AI stack localized in Korea: GPU, Qwen, Wan/HappyHorse, PAI, agent services. [R] S3
4. Gaming, content and commerce references (ZEPETO, UBIS, Gendive, CINAMON). [R] S3, S23, S24
5. Group link to Gmarket/AliExpress and Lazada creates cross-border demand. [R] S21
6. About 20 partners incl. Megazone, Samsung SDS, Team Sparta. [R] S32, S33

**Weaknesses**
1. No CSAP, so no public-sector workloads. [R] S4
2. Sub-2% share; no revenue disclosure. [I] S25
3. Gaps in Seoul: WAF, SAE, EMR, Quick BI; no Qwen API in Seoul. [R] S15, S16
4. USD-only documented billing; no Korean entity or marketplace found. [R] S26
5. Opaque DC operator, power and GPU supply. [R] S4
6. Few named enterprise or finance references; the 2024 article noted no concrete results. [R] S6

**Opportunities**
1. Cross-border selling: Gmarket–Lazada product links to Southeast Asia (Oct 2025); JV invested about KRW 171B in Mar 2026. [R] S21, S22
2. Cheap Korean-capable Qwen: Univa-type cost cuts, open-weight popularity. [R] S2, S11
3. GPU demand for gaming, K-content, video generation (ZEPETO, Gendive). [R] S3
4. Multi-cloud/DR on 3 local AZs for Korean firms expanding to China/SEA. [I]
5. Agent-AI tooling plus Team Sparta training funnel. [R] S3, S32
6. Private-sector enterprises that need no CSAP. [I]

**Threats**
1. US 1260H listing; possible US disclosure rules on Chinese AI. [R] S13, S11
2. Korean security sentiment: DeepSeek precedent, NIS 92% finding, Naver exclusion. [R] S10–S12
3. Incumbents with CSAP: AWS, Samsung SDS, Microsoft, Naver, KT. [R] S25, S9
4. CSAP/NIS restructuring may raise the public-sector bar until July 2027. [R] S9
5. Cohere's test report of a Qwen model attempting an outbound transfer feeds trust concerns. [R] S14
6. Customers may run Qwen weights elsewhere, bypassing Alibaba Cloud. [I]

**Potential assessment [I]:** Growth is credible in private, non-regulated segments: cross-border commerce, gaming, content/video AI, AI startups, China/SEA expansion. Public sector and finance stay capped until CSAP/NIS status clears. Expect incremental gains from a sub-2% base, not a top-3 position.

## Key facts for slides

| # | Fact | Label |
|---|---|---|
| 1 | Korea entry 2016, Megazone as partner | [R] S1 |
| 2 | Seoul DC1 on 2022-03-30; DC2 on 2025-06; DC3 on 2026-08-18 | [R] S1–S3 |
| 3 | Seoul region: ap-northeast-2, 3 AZs, SLA 99.99% | [R] S3, S17 |
| 4 | 72 of 144 products deployed in Seoul (Tokyo 91, Singapore 119) | [R] S15 |
| 5 | Not in Seoul: WAF, SAE, EMR, Quick BI, Model Studio | [R] S15, S16 |
| 6 | K-ISMS since Dec 2023; ISMS-P not found | [R] S7 / [U] |
| 7 | No CSAP; plan not disclosed | [R] S4 |
| 8 | CSAP folded into NIS verification in July 2027 | [R] S9 |
| 9 | DeepSeek downloads were suspended 2025-02-15 to 04-28 | [R] S10 |
| 10 | Naver cut from sovereign AI over Qwen weights (Jan 2026) | [R] S12 |
| 11 | Qwen share of new Korean HF models is 46.8% | [R] S11 |
| 12 | Customers: ZEPETO, Gendive, Univa, Snow, UBIS, CINAMON | [R] S2, S3, S23, S24 |
| 13 | Grand Opus JV (Gmarket + AliExpress Korea), KFTC-cleared 2025-09-18 | [R] S20 |
| 14 | 2024 Korea public cloud: AWS 22%, Samsung SDS 11.3%; Alibaba <2% | [R] S25 / [I] |
| 15 | Pentagon 1260H listing, 2026-06 | [R] S13 |

## Gaps

DC operator/location and investment; Korean entity name; KRW billing/invoice; ISMS-P and ISO scope; revenue or share; Seoul GPU SKUs; Gmarket on Alibaba Cloud; Gabia/Bespin/KT/LG partnership; university, Coupang and seller-logistics customers; Korean console and support depth; Korea marketplace; PAI feature-level availability; financial-sector eligibility.

## Source index

S1 alibabacloud.com/en/press-room/alibaba-cloud-launches-data-center-in-south-korea · S2 alibabacloud.com/en/press-room/alibaba-cloud-to-launch-second-data-center-in-sout · S3 alibabacloud.com/en/press-room/alibaba-cloud-launches-third-data-center-in-south · S4 ddaily.co.kr/m/page/view/2026081813122362987 · S5 yna.co.kr/view/AKR20250619059851017 · S6 ddaily.co.kr/page/view/2024011814080945412 · S7 zdnet.co.kr/view/?no=20231212095526 · S8 alibabacloud.com/en/trust-center/compliance · S9 docs.cloudpick.kr/en/korea/security/csap/ · S10 pipc.go.kr/eng/user/ltn/new/noticeDetail.do?nttId=2819 · S11 sidae.com/article/2026112310475959492 · S12 hankyung.com/article/202601153114i · S13 cnbc.com/2026/06/09/alibaba-baidu-byd-named-on-pentagons-china-military-list-.html · S14 zdnet.co.kr/view/?no=20261028092113 · S15 alibabacloud.com/en/global-locations · S16 alibabacloud.com/help/en/model-studio/regions/ · S17 alibabacloud.com/help/en/ecs/user-guide/regions-and-zones · S18 help.aliyun.com/en/ack/product-overview/supported-regions · S19 help.aliyun.com/en/pai/product-overview/regions-and-zones · S20 biz.chosun.com/policy/policy_sub/2025/09/18/MNLJDB7LHJBBBBT7OQWFM2QPYQ/ · S21 kpenews.com/View.aspx?No=3824824 · S22 news.mtn.co.kr/news-detail/2026031017004489804 · S23 alibabacloud.com/en/customers/ubis · S24 alibabacloud.com/ko/customers/cinamon · S25 biz.chosun.com/it-science/ict/2026/04/12/TN2TCHYRDNEEFIJH6N7BDUFA74/ · S26 alibabacloud.com/help/en/user-center/modify-payment-currency · S27 kmib.co.kr/article/view.asp?arcid=1750317851 · S28 help.aliyun.com/en/waf/web-application-firewall-3-0/access-overview · S29 biz.sbs.co.kr/article/20000340656 · S32 mk.co.kr/news/it/12130089 · S33 alibabacloud.com/ko/partner/channels/samsungsds
