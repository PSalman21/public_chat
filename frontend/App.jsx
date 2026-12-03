import { useEffect,useRef,useState } from "react";
const WS_URL = "ws://localhost:8000/ws";
function Login({onJoin}){
    const [name, setName] = useState("");
    const submit = (e) => {
        e.preventDefault();
        if (name.trim()) onJoin(name.trim());
    
    }   
return(
    <form className="box" onSubmit={submit}>
        <h1>Вход в аккаунт</h1>
        <input value={name} on onChange={(e)=> setName(e.target.value)}placeholder="Ваше имя" autoFocus/>
        <button>Войти</button>
    </form>
)
}

function Chat({username,onLeave}){
    const [message,setMessages]=useState([]);
    const [text,setText] = useState([])
    const wsRef = useRef(null);
    const endRef = useRef(null);
}

export default function App(){
    const[username, setUsername] = useState(null);
    return username ? <Chat username = {username} onLeave = {()=>setUsername(null)} /> : <Login onJoin= {setUsername}/>;
}

