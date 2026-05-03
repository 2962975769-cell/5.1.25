from django.shortcuts import render
from django.http import HttpResponse

def home(request):
    html = """
    <!DOCTYPE html>
    <html lang="zh-CN">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>智慧猫咪社区服务平台</title>
        <style>
            * { margin: 0; padding: 0; box-sizing: border-box; }
            body { font-family: 'Microsoft YaHei', sans-serif; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); min-height: 100vh; }
            .container { max-width: 1200px; margin: 0 auto; padding: 20px; }
            .header { text-align: center; padding: 40px 20px; color: white; }
            .header h1 { font-size: 2.5rem; margin-bottom: 10px; text-shadow: 2px 2px 4px rgba(0,0,0,0.3); }
            .header p { font-size: 1.2rem; opacity: 0.9; }
            .features { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 20px; margin-top: 40px; }
            .feature-card { background: white; border-radius: 15px; padding: 30px; box-shadow: 0 10px 30px rgba(0,0,0,0.2); transition: transform 0.3s ease; }
            .feature-card:hover { transform: translateY(-5px); }
            .feature-card h3 { color: #667eea; margin-bottom: 15px; font-size: 1.3rem; }
            .feature-card p { color: #666; line-height: 1.6; }
            .feature-icon { font-size: 3rem; margin-bottom: 15px; }
            .api-info { margin-top: 40px; background: rgba(255,255,255,0.1); border-radius: 15px; padding: 30px; color: white; }
            .api-info h3 { margin-bottom: 20px; }
            .api-endpoints { display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 15px; }
            .api-endpoint { background: rgba(255,255,255,0.2); padding: 15px; border-radius: 10px; }
            .api-endpoint strong { display: block; margin-bottom: 5px; }
        </style>
    </head>
    <body>
        <div class="container">
            <div class="header">
                <h1>🐱 智慧猫咪社区服务平台</h1>
                <p>融合猫咪健康管理、邻里互助与AI行为分析的综合服务平台</p>
            </div>
            
            <div class="features">
                <div class="feature-card">
                    <div class="feature-icon">📋</div>
                    <h3>猫咪档案管理</h3>
                    <p>创建和管理猫咪档案，记录疫苗接种、日常饮食、健康状况等重要信息，为每只猫咪建立完整的健康档案。</p>
                </div>
                
                <div class="feature-card">
                    <div class="feature-icon">🤝</div>
                    <h3>邻里互助服务</h3>
                    <p>发布遛猫、寄养、医疗陪护等互助需求，通过地理位置和技能标签智能匹配服务提供者，构建温馨社区。</p>
                </div>
                
                <div class="feature-card">
                    <div class="feature-icon">🤖</div>
                    <h3>AI行为分析</h3>
                    <p>集成AI摄像头识别猫咪行为，实时监测异常活动和情绪状态，自动生成健康报告并推送预警通知。</p>
                </div>
                
                <div class="feature-card">
                    <div class="feature-icon">⏰</div>
                    <h3>时间银行机制</h3>
                    <p>互助服务可兑换时长或商品，鼓励社区互助精神，让每一份爱心都能得到回报。</p>
                </div>
            </div>
            
            <div class="api-info">
                <h3>🔌 API 接口概览</h3>
                <div class="api-endpoints">
                    <div class="api-endpoint">
                        <strong>用户认证</strong>
                        /api/users/
                    </div>
                    <div class="api-endpoint">
                        <strong>猫咪管理</strong>
                        /api/cats/
                    </div>
                    <div class="api-endpoint">
                        <strong>互助服务</strong>
                        /api/services/
                    </div>
                    <div class="api-endpoint">
                        <strong>时间银行</strong>
                        /api/time-bank/
                    </div>
                    <div class="api-endpoint">
                        <strong>AI分析</strong>
                        /api/ai-analysis/
                    </div>
                    <div class="api-endpoint">
                        <strong>管理后台</strong>
                        /admin/
                    </div>
                </div>
            </div>
        </div>
    </body>
    </html>
    """
    return HttpResponse(html)
