# 从 fastapi 库导入 FastAPI 类，用来创建 Web 应用
from fastapi import FastAPI
# 从 api.knowledge 导入路由对象，注册四个文档管理接口
from api.knowledge import router as knowledge_router
# 从 api.chat 导入路由对象，注册四个对话接口
from api.chat import router as chat_router
# 从 db.mysql_client 导入建表函数，启动时初始化表
from db.mysql_client import init_table

# 创建 FastAPI 应用实例，并设置接口文档的标题
app = FastAPI(title="RAG 知识库管理系统")

# 在应用启动时初始化数据库表
@app.on_event("startup")
def startup():
    # 尝试建表，失败时只打印警告，保证服务仍能启动
    try:
        # 调用建表函数
        init_table()
    # 若数据库连接失败
    except Exception as error:
        # 打印警告信息，提示检查 .env 配置
        print(f"[警告] 数据库初始化失败，请检查 .env 中的 MySQL 配置：{error}")

# 注册文档管理相关的路由
app.include_router(knowledge_router)
# 注册对话相关的路由
app.include_router(chat_router)

# 定义根路径接口，用于健康检查
@app.get("/")
def root():
    # 返回服务运行信息
    return {"message": "RAG 知识库管理系统运行中"}

# 仅当本文件被直接运行（而非被导入）时才执行下面的启动代码
if __name__ == "__main__":
    # 导入 uvicorn，用它作为 ASGI 服务器来运行应用
    import uvicorn

    # 启动服务，监听所有网卡的 8000 端口
    uvicorn.run(app, host="0.0.0.0", port=8000)
