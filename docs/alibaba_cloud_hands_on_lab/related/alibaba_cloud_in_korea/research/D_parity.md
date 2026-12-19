# D. Portfolio & Parity: Alibaba Cloud vs AWS / Azure in Korea
Date 2026-12-13. Author: Microsoft Korea STU. Labels: **[R]** reported (source key), **[I]** inferred by me, **[U]** unverified or not retrievable. Verdicts are my judgement ([I]) unless stated.

## 1. Alibaba Cloud global portfolio
- 160+ cloud products, 50+ industry solutions, 5M customers, 200+ countries [R S1]. Alibaba's own mapping page lists dozens of AWS/Azure-equivalent services [R S2]; no official total beyond "160+".
- Footprint: 106 AZs in 31 regions [R S3]. The Aug-2026 press release still said 104 AZs / 30 regions [R S4]. Japan (Tokyo) has 5 AZs, Singapore 4, Seoul 3 [R S3].
- Families (all in S2): Elastic Computing (ECS, GPU); Storage (OSS, NAS, CPFS); Database (PolarDB, Tair, Lindorm, Tablestore, MongoDB, AnalyticDB); Big Data (MaxCompute, Hologres, Flink, EMR); AI (Model Studio, PAI, Qwen, Wan); Containers (ACK, ACS, ECI, SAE); Serverless (Function Compute); Middleware (ApsaraMQ, API Gateway, EventBridge); Network (CEN, Express Connect, CDN 3,200+ nodes [R S5]); Security (Security Center, WAF, Anti-DDoS, KMS); DevOps (Flow, Codeup); hybrid (CloudBox, ENS, ACK Edge; Apsara Stack [U] not seen on the mapping page); Marketplace (marketplace.alibabacloud.com).
- Qwen: 460–470+ open-source models, 300K–330K derivatives, 3B+ downloads [R S1, S4].

## 2. Infrastructure in Korea
| Provider | Korea footprint |
|---|---|
|**Alibaba**|Entered 2016. All 3 data centers are in Seoul (ap-northeast-2, zones A/B/C [R S6]): 1st in 2022, 2nd Jun 2025, 3rd on 2026-08-18 [R S4, S7]. Korea-region SLA raised 99.95% → 99.99% [R S7]. K-ISMS since 2023-12 [R S8]. CSAP/public sector: "nothing finalized" [R S7]. About 20 Korean partners incl. Megazone Cloud and TeamSparta; customers ZEPETO (Naver Z) and Gendive/Zendive [R S4, S7]. Part of the US$53B AI/cloud plan [R S4].|
|**AWS**|Seoul (ap-northeast-2) since 2016; 4 AZs since 2020-07-16 [R S9]. Global 127 AZs / 40 regions [R S10]. Cumulative investment ₩12.6T (2018–2031), reconfirmed 2026-05-20 [R S11]; SK–AWS Ulsan AI Zone, 60,000 GPUs, 103 MW, from 2027 [R S12]. Plans CSAP certification (Apr 2026, secondary media) [U]. Seoul service count and Local Zone: not found [U].|
|**Azure**|Korea Central (Seoul, 3 AZs) paired with Korea South (Busan, no AZs) [R S13]. Foundry Korea Central lists GPT-4.1/4o/5.x/6.x, DeepSeek-V3.2, Llama-3.3 and Cohere, varying by deployment type [R S14]. GPU SKUs in Korea: [U]. Planned 125 MW Busan DC reportedly stalled at grid review; Microsoft said to be weighing Japan (single Korean-media source) [R S15, unconfirmed]. AI Tour Seoul 2026-03-26: Copilot Wave 3, M365 E7 [R S16].|
|**Google**|Seoul (asia-northeast3), 3 zones, launched 2020-02-18 [R S17]. 2025–26 investments: [U].|
|**Local**|Naver Cloud (A100/H100 clusters, HyperCLOVA X), KT Cloud (A100/V100, own LLM), NHN Cloud; with Samsung SDS, about 35–40% of Korean IaaS and strong in CSAP-gated public work [secondary, low confidence, S18]. Korea cloud market $12.46B in 2026 [secondary, S19].|

## 3. Parity table (Alibaba Seoul = ap-northeast-2)
Seoul evidence: "EP" = the product's official endpoint/region list includes Seoul (S20 = per-product pages). An endpoint listing strongly suggests, but does not prove, commercial availability. No official Seoul availability matrix was retrievable, so unchecked rows stay [U]. Source for each equivalence = S2 [R] unless stated.

|Category|AWS|Azure|Alibaba|In Seoul?|Verdict · reason · confidence|
|---|---|---|---|---|---|
|VM compute|EC2|VMs|ECS|Yes, 3 zones [R S6]|**Parity**: core IaaS [R]|
|Serverless functions|Lambda|Functions|Function Compute|Yes: container runtime, async, GPU instances [R S21]|**Parity** [R]|
|Serverless apps|Fargate, App Runner|ACI|ACS, ECI, SAE|SAE endpoint list has no Seoul [R S22]; ACS [U]|**Partial**: Gartner-cited SAE absent in Seoul [R+I]|
|Managed Kubernetes|EKS|AKS|ACK|Yes: Pro, Dedicated, Serverless Pro, Edge Pro; ACK One registered clusters no [R S23]|**Parity** [R]|
|GPU compute|P-series (H100/H200/B200 class)|ND-series|EGS: L20, A10, A30, V100, T4|[U]. Docs say some families need sales contact [R S24]|**Gap/[U]**: no H100/H200/B200 confirmed in Seoul; AWS/Azure Korea GPU SKUs also [U]|
|Managed Kafka|MSK|Event Hubs (Kafka)|ApsaraMQ for Kafka|EP [R S20]|**Parity** [R]|
|Messaging/events|Amazon MQ, EventBridge|Service Bus, Event Grid|RabbitMQ, RocketMQ, EventBridge|RocketMQ EP; EventBridge [U]|**Parity/[U]**|
|Stream processing|Managed Flink, Kinesis|Stream Analytics|Realtime Compute for Flink|EP [R S20]|**Parity** [R]|
|Data warehouse|Redshift|Synapse/Fabric|MaxCompute, AnalyticDB, Hologres|EP for all three [R S20]|**Parity**; scale advantage [I]|
|Lakehouse/catalog|Lake Formation, EMR|Fabric, Databricks|DLF, EMR|DLF 2.0 endpoint list lacks Seoul [R S25]; EMR [U]|**Partial** [R+I]|
|OLTP relational|Aurora|Azure SQL Hyperscale|PolarDB MySQL/PG|EP [R S20]|**Parity**; Alibaba stronger at scale [I]|
|NoSQL|DynamoDB|Cosmos DB|Lindorm, Tablestore, MongoDB|[U] (endpoint pages not retrievable)|**Partial/[U]**|
|Cache|ElastiCache|Azure Cache for Redis|Tair|EP [R S20]|**Parity** [R]|
|Object storage|S3|Blob|OSS|EP [R S20]|**Parity** [R]|
|File storage|EFS, FSx|Azure Files|NAS, CPFS|[U]|**[U]**|
|AI model hub|Bedrock|Foundry/Azure OpenAI|Model Studio (Qwen, Wan, third-party)|**Not listed**: Singapore, US, Beijing, HK, Frankfurt, Tokyo only [R S26]|**Gap in Korea**: calls likely go to Singapore/global endpoints [I]; Azure serves GPT in Korea Central [R S14]|
|ML platform|SageMaker|Azure ML|PAI (DSW, EAS)|EP [R S20]|**Parity**; PAI-Lingjun [U]|
|Vector DB|OpenSearch, pgvector|AI Search|Dash Vector, OpenSearch, AnalyticDB|ADB-PG EP; Dash Vector [U]|**Partial**|
|Speech|Transcribe, Polly|Azure Speech|Speech Interaction, Voice Service; Qwen ASR/TTS via Model Studio|[U]; Qwen via Model Studio not Seoul|**Gap/[U]**: Korean quality untested|
|Identity|IAM, Identity Center|Entra ID|RAM|Global control plane [I]|**Partial**: no Entra-class workforce suite [I]|
|Keys/HSM|KMS, CloudHSM|Key Vault, HSM|KMS, Cloud HSM|[U]|**[U]**|
|Threat/posture|GuardDuty, Security Hub|Defender, Sentinel|Security Center, Agentic SOC|Security Center EP; Agentic SOC launched in Korea [R S20, S7]|**Partial**: smaller SIEM ecosystem [I]|
|WAF/DDoS|WAF, Shield|WAF, DDoS Protection|WAF 3.0, Anti-DDoS|Endpoint doc lists Singapore only [R S27]; Seoul [U]|**[U]**|
|Confidential computing|Nitro Enclaves|Confidential VMs|ECS confidential computing|Not researched|**[U]**|
|Sovereign/compliance|CSAP planned (secondary) [U]|CSAP status [U]|K-ISMS only|N/A|**Gap** for public sector [R S7, S8]|
|Hybrid/edge|Outposts, Local Zones|Arc, Azure Stack|CloudBox, ENS, ACK Edge|ACK Edge Pro in Seoul [R S23]; Apsara Stack Korea [U]|**Partial** [I]|
|Network backbone|Direct Connect, TGW|ExpressRoute, vWAN|Express Connect, CEN, Global Accelerator|CEN Seoul↔China [I]|**Alibaba stronger** for China links [I]|
|CDN/edge|CloudFront|Front Door, CDN|CDN, ESA|3,200+ global nodes [R S5]; Korea PoPs [U]|**Parity** [I]|
|Observability|CloudWatch, X-Ray|Monitor, App Insights|SLS, ARMS|ARMS EP [R S20]; SLS [U]|**Parity** [R+I]|
|DevOps|CodePipeline|Azure DevOps, GitHub|Flow, Codeup|[U]|**Gap** vs GitHub gravity [I]|
|SaaS productivity|Chime, WorkMail|M365, Dynamics, Power Platform, GitHub|DingTalk, YiDA, Quick BI|N/A; Korean footprint [U]|**Gap**: installed base [I]|
|Marketplace|AWS Marketplace|Azure Marketplace|Alibaba Cloud Marketplace|Listing counts [U]|**Gap** [I]|
|Partner ecosystem|Large|Large|~12,000 global, ~20 in Korea [R S4]|N/A|**Gap** [R+I]|
|Regions/AZs|127 AZs / 40 [R S10]|70+ regions [R S28]|106 AZs / 31 [R S3]|3 AZs [R S6]|**Partial**: fewer regions, #1 APAC share [R S33]|

## 4. Korea-specific gaps and strengths
**Not at parity**
1. Model Studio/Qwen API has no Seoul region [R S26]. Korean data residency for LLM calls is unproven; Alibaba's Korea head says Korea-region data is not moved overseas without customer consent [R S7]; this covers Seoul-stored data, not Model Studio calls [I].
2. No CSAP found; public-sector entry "not finalized" [R S7, S8], so CSAP-gated public/financial workloads are not addressable [I]. AWS is pursuing CSAP [U].
3. GPU supply in Seoul unverified [U]; AWS announced a 60,000-GPU Ulsan AI Zone [R S12].
4. Some Seoul gaps: SAE, DLF 2.0, ACK One [R S22, S25, S23].
5. Ecosystem: about 20 partners, Megazone-centric, no enterprise SaaS peer to M365 [R S4, I].
6. SLA/support: Korea SLA 99.99% only since Aug 2026 [R S7]; Korean-language support depth [U].

**Stronger**
- China/APAC connectivity through CEN and Chinese regions; Alibaba plans to help Korean firms expanding overseas use its China/Asia infrastructure [R S7]. Native China presence [I].
- E-commerce/gaming stack (traditional strengths per Yoon) [R S7].
- Price-performance: "relative value for money" vs US hyperscalers [R S7]; no verified percentage [U].
- Open-weight Qwen (3B+ downloads) [R S4]. PolarDB/MaxCompute scale [I].

## 5. Analyst views
- **Gartner MQ Strategic Cloud Platform Services (formerly CIPS)**, 2026-09-01: Alibaba is a Leader for the first time, the only Chinese and only APAC Leader [R S30]; AWS, Google, Microsoft, Oracle also Leaders (aggregator, secondary). 2024: moved Niche → Challenger (secondary). 2025 placement [U].
- **Gartner** 2025-11: Leader in Cloud-Native Application Platforms and Container Management [R S31]. 2026: Leader in GenAI Model Providers [R S32].
- **Gartner IaaS share 2025**: #1 APAC (22.5%), #4 global (7.7%) [R S33].
- **Forrester Wave Public Cloud Platforms Q3 2026**: Leader, only APAC Leader, 2nd-highest Current Offering, no significant gaps identified [R S34]. AI Infrastructure Wave Q4 2025: Leader [R S35].
- **IDC MarketScape APAC**: not found [U].

## 6. Key facts for slides
|#|Fact|Label|
|---|---|---|
|1|106 AZs / 31 regions globally|R S3|
|2|160+ products, 5M customers|R S1|
|3|Seoul: 3 DCs (2022, 2025, 2026-08-18), all in Seoul|R S4|
|4|Korea SLA 99.95% → 99.99%|R S7|
|5|K-ISMS yes; CSAP "not finalized"|R S7, S8|
|6|About 20 Korean partners|R S4|
|7|AWS Seoul: 4 AZs; ₩12.6T through 2031|R S9, S11|
|8|Azure Korea Central: 3 AZs; Korea South: none|R S13|
|9|Azure Foundry serves GPT in Korea Central|R S14|
|10|Qwen API (Model Studio) not in Seoul|R S26|
|11|Gartner 2026 Leader (first time)|R S30|
|12|Forrester Q3 2026 Leader|R S34|
|13|#1 APAC IaaS share 22.5%|R S33|
|14|Seoul has FC, ACK, PolarDB, MaxCompute, Kafka, PAI|R S20–S23|
|15|SAE and DLF 2.0 not in Seoul|R S22, S25|

**Gaps:** AWS Seoul service count and Local Zone; Azure/Google GPU in Korea; Google 2025–26 investment; Alibaba GPU SKUs, Lindorm, Tablestore, SLS, WAF, Dash Vector, confidential computing in Seoul; Alibaba 2025 Gartner placement; IDC; independent price data; Korea market share for Alibaba.

## Sources
S1 alibabacloud.com/es/about/index-2026 · S2 alibabacloud.com/en/product/product-mapping (updated 2026-11-27) · S3 alibabacloud.com/en/global-locations · S4 alibabacloud.com/en/press-room/alibaba-cloud-launches-third-data-center-in-south · S5 alibabacloud.com/en/product/cdn · S6 alibabacloud.com/help/en/ecs/product-overview/regions-and-zones · S7 finance.biggo.com/news/51af2a8b-7b92-441a-afd0-bfa970747ec6 (2026-08-18 briefing; Korean confirmation v.daum.net/v/20260818143303793) · S8 alibabacloud.com/en/trust-center/k-isms · S9 aws.amazon.com/blogs/aws/now-open-fourth-availability-zone-in-the-aws-asia-pacific-seoul-region/ · S10 aws.amazon.com/about-aws/global-infrastructure/ · S11 zdnet.co.kr/view/?no=20260520123416 · S12 eng.sk.com/news/sk-group-and-aws-team-up-to-build-cloud-computing-infrastructure-to-support-ai-innovation · S13 learn.microsoft.com/en-us/azure/reliability/regions-list · S14 learn.microsoft.com/en-us/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure-region-availability · S15 news.tvchosun.com/site/data/html_dir/2026/12/13/2026121390148.html · S16 news.microsoft.com/source/asia/2026/03/26/microsoft-positions-korea-as-a-global-ai-hub-moving-beyond-experimentation-to-full-scale-frontier-transformation/ · S17 cloud.google.com/blog/products/infrastructure/new-gcp-region-in-seoul · S18 seraphim.vn/pages/cloud-services-south-korea · S19 mordorintelligence.com/fr/industry-reports/south-korea-cloud-computing-market · S20 alibabacloud.com/help/en/{polardb, maxcompute, flink, redis, oss, security-center, arms, apsaramq-for-rocketmq} endpoint/region pages (Seoul = ap-northeast-2 listed) · S21 alibabacloud.com/help/en/functioncompute/regions · S22 alibabacloud.com/help/en/sae/developer-reference/api-sae-2019-05-06-endpoint · S23 alibabacloud.com/help/en/ack/product-overview/supported-regions · S24 alibabacloud.com/help/en/egs/gpu-accelerated-compute-optimized-instance-families · S25 alibabacloud.com/help/en/dlf/dlf-2-0/developer-reference/api-dlfnext-2025-03-10-endpoint · S26 alibabacloud.com/help/en/model-studio/regions/ · S27 alibabacloud.com/help/en/waf/web-application-firewall-3-0/developer-reference/api-waf-openapi-2021-10-01-endpoint · S28 learn.microsoft.com/en-us/azure/reliability/regions-overview · S30 alibabacloud.com/en/about/gartner-scps-2026 · S31 alibabacloud.com/en/press-room/alibaba-cloud-recognized-as-a-leader-in-two · S32 alibabacloud.com/en/press-room/leader-in-gartner-magic-quadrant-for-generative-ai · S33 alibabacloud.com/en/press-room/alibaba-maintains-leading-position-by-revenue · S34 alibabacloud.com/en/about/forrester-pcp-2026 · S35 alibabacloud.com/tc/press-room/alibaba-cloud-recognized-as-a-leader-in-ai-infra
