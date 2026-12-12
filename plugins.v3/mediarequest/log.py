"""插件日志格式：与仓库内其他插件一致，“【分类】动作：对象（细节，细节）”，空的细节自动略去。"""


def fmt(tag, action, *details, subject=''):
    """生成一条日志：有对象时“【分类】动作：对象（细节，细节）”，没有对象时“【分类】动作：细节，细节”。"""
    text = '【%s】%s' % (tag, action)
    details = '，'.join(str(detail) for detail in details if detail)
    if subject:
        return text + '：' + str(subject) + ('（%s）' % details if details else '')
    return text + ('：' + details if details else '')


def account(addr):
    """发给管理员的消息里的聊天账号：渠道（实例）的用户 ID。"""
    return '%s（%s）的用户 %s' % (addr.channel, addr.source, addr.userid)


def who(addr):
    """日志里的用户定位：渠道·实例·用户 ID。"""
    return '%s·%s·%s' % (addr.channel, addr.source, addr.userid) if addr else '插件页面'
